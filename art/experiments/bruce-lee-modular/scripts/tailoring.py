"""Correct the remaining exposed edge contacts in animation space. Never smooth after fitting."""

from math import exp
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
import bpy
import numpy as np

from ensemble import SPEC, resolve
from needlework import pose, rest
from studio import bind, check, coords, ease, weights, set_coords
from wardrobe import J, g


def fit_ankles(panel, arm):
    """Gather the leg into an elastic cuff. The rim rests on the foot through deep flexion."""
    track = panel.name.endswith("_Tracksuit")
    rows = weights(panel)
    for v in panel.data.vertices:
        p = v.co
        if p.z >= 0.257:
            continue
        side = "r" if p.x < 0 else "l"
        foot = "foot_" + side
        ankle = J[foot]
        fwd = J["ball_" + side] - ankle
        fwd.z = 0.0
        fwd.normalize()
        offset = p - ankle
        offset.z = 0.0
        toe = offset.dot(fwd)
        radial = offset.normalized()
        if track:
            lift = 0.029 + 0.019 * ease(-0.034, 0.047, toe)
            p.z += lift * ease(0.212, 0.080, p.z)
            p += radial * (0.0041 * ease(0.181, 0.124, p.z))
        else:
            p += radial * (0.0056 * ease(0.190, 0.116, p.z))
        portion = ease(0.128, 0.249, p.z)
        row = {k: w * portion for k, w in rows[v.index].items()}
        row[foot] = row.get(foot, 0.0) + 1 - portion
        rows[v.index] = row
    panel.data.update()
    bind(panel, arm, rows)


def seated_ease(garment, belt, arm):
    """Allow for the right thigh rotating towards the waist as the other knee buckles."""
    rows = None if belt else weights(garment)
    for vertex in garment.data.vertices:
        p = vertex.co
        if p.z > 1.13:
            continue
        flank = exp(
            -(((p.x + 0.128) / 0.066) ** 2) - ((p.y + 0.099) / 0.095) ** 2 - ((p.z - 0.934) / 0.084) ** 2
        )
        radial = Vector((p.x, p.y + 0.029, 0)).normalized()
        if belt:
            tails = ease(0.900, 0.816, p.z) * ease(-0.080, -0.168, p.y)
            p.y -= 0.014 * tails
            p += 0.010 * flank * radial
        else:
            x, y, z = p
            hem = exp(-(((abs(p.x) - 0.079) / 0.042) ** 2) - ((p.z - 0.822) / 0.050) ** 2)
            p.y -= 0.026 * hem * ease(-0.043, -0.129, p.y)
            p += 0.009 * flank * radial
            flare = ease(0.931, 0.832, z) * ease(0.012, -0.096, y) * ease(0.012, 0.125, abs(x))
            p.x += (0.008 if x > 0 else -0.008) * flare
            p.y -= 0.009 * flare
            # Bias the fold in opposite directions across the two hips.
            p.y += 0.003 * exp(
                -(((x - 0.162) / 0.035) ** 2) - ((y + 0.094) / 0.056) ** 2 - ((z - 0.938) / 0.035) ** 2
            )
            p.y -= 0.0025 * exp(
                -(((p.x + 0.143) / 0.035) ** 2) - ((p.y + 0.131) / 0.056) ** 2 - ((p.z - 0.86) / 0.035) ** 2
            )
            # Couple the front hem to the lifting thigh without pinning the middle
            # of the tunic to either leg. Leave the back free to drape from the hip.
            amt = 0.34 * min(1, max(0, (0.969 - z) / 0.159)) * ease(0.007, -0.118, y)
            if amt:
                row = {k: w * (1 - amt) for k, w in rows[vertex.index].items()}
                for side, sgn in (("r", -1), ("l", 1)):
                    share = amt * ease(-0.06, 0.06, x * sgn)
                    for key, part in (("thigh_", 0.84), ("thigh_twist_01_", 0.16)):
                        row[key + side] = row.get(key + side, 0.0) + part * share
                rows[vertex.index] = row
    garment.data.update()
    if rows is not None:
        bind(garment, arm, rows)


def pressed_folds(panel, arm, n):
    """Keep the lining inside the bend of the sleeve when the guard closes."""
    p = coords(panel)
    inner = p[n : 2 * n]
    x, y, z = inner.T
    if panel.name.endswith("_Tracksuit"):
        a, b, c = p.T
        # Give the elbow head a little length to slide into the raised forearm.
        c -= 0.0045 * g(abs(a) - 0.395, 0.049) * g(b + 0.049, 0.039) * g(c - 1.16, 0.042)
        set_coords(panel, p)
        # Isolate the rim from clavicle torsion during the overhead salute.
        share = 0.56 * g(abs(a) - 0.071, 0.026) * g(b + 0.003, 0.026) * g(c - 1.465, 0.031)
        rows = weights(panel)
        neutral = {"head": 0.73, "spine_04": 0.2106, "spine_05": 0.0378, "neck_01": 0.0216}
        for i in np.flatnonzero(share > 0.0001):
            row = {k: (1 - share[i]) * v for k, v in rows[i].items()}
            for key, value in neutral.items():
                row[key] = row.get(key, 0.0) + share[i] * value
            rows[i] = row
        bind(panel, arm, rows)
        return
    collar = g(abs(x) - 0.052, 0.039) * g(y + 0.062, 0.044) * g(z - 1.43, 0.033)
    elbow = g(abs(x) - 0.393, 0.051) * g(y + 0.053, 0.049) * g(z - 1.158, 0.051)
    p[:n] += (inner - p[:n]) * (0.83 * np.maximum(collar, elbow))[:, None]
    set_coords(panel, p)
    # Interpolate only the bone influences in a one-ring neighbourhood. Use
    # the same binding on both surfaces. The fitted inner points stay fixed.
    amount = 0.36 * g(abs(x) - 0.229, 0.044) * g(y - 0.071, 0.045) * g(z - 1.166, 0.037)
    rows = weights(panel)
    panel.data.calc_loop_triangles()
    t = np.empty((len(panel.data.loop_triangles), 3), dtype=np.int32)
    panel.data.loop_triangles.foreach_get("vertices", t.ravel())
    t = t[t.max(axis=1) < n]
    adjacent = {}
    for a, b, c in t[np.any(amount[t] > 0.00005, axis=1)]:
        for i, j, k in ((a, b, c), (b, c, a), (c, a, b)):
            if amount[i] > 0.00005:
                adjacent.setdefault(i, set()).update((j, k))
    for i, neighbours in adjacent.items():
        w = {k: v * (1 - amount[i]) for k, v in rows[i + n].items()}
        for j in sorted(neighbours):
            for k, value in rows[j + n].items():
                w[k] = w.get(k, 0) + value * amount[i] / len(neighbours)
        rows[i] = w
    for i in adjacent:
        rows[i + n] = rows[i]
    bind(panel, arm, rows)


def fit_motion(arm, pieces, report):
    body = pieces["Body"]
    for key in ("Tracksuit", "MandarinShirt"):
        pressed_folds(pieces[key], arm, report["clearance"][key]["verified_vertices"])
    for key in ("Tracksuit", "KungFuPants"):
        fit_ankles(pieces[key], arm)
    # The left forearm closes against the biceps when the opposite hand strikes.
    # Compress the inner elbow fold on the upper sleeve instead of flaring the cuff.
    crease = J["lowerarm_l"].lerp(J["upperarm_l"], 0.24)
    jersey = pieces["Tracksuit"]
    for v in jersey.data.vertices:
        p = v.co
        d = ((p.x - crease.x) / 0.064) ** 2 + ((p.z - crease.z) / 0.058) ** 2
        p.y += 0.0116 * exp(-d) * ease(0.0, -0.017, p.y) * ease(0.2, 0.242, p.x)
    jersey.data.update()
    # Gather a little slack below the left knee under the resting fingers.
    for v in pieces["KungFuPants"].data.vertices:
        p = v.co
        p.x -= 0.004 * exp(
            -(((p.x - 0.209) / 0.056) ** 2) - ((p.z - 0.363) / 0.045) ** 2 - ((p.y + 0.045) / 0.045) ** 2
        )
        p.y -= 0.003 * exp(
            -(((p.x + 0.092) / 0.035) ** 2) - ((p.y + 0.131) / 0.056) ** 2 - ((p.z - 0.917) / 0.035) ** 2
        )
    pieces["KungFuPants"].data.update()
    for key, cut in (("Tracksuit", 0.007), ("MandarinShirt", 0.012)):
        for v in pieces[key].data.vertices:
            p = v.co
            p.z -= cut * ease(1.42, 1.466, p.z) * ease(-0.008, -0.065, p.y) * ease(0.075, 0.027, abs(p.x))
            if key == "MandarinShirt":
                # Ease the piping around the turn under the jaw. Include the
                # whole stand here so the stitched cord keeps its attachment.
                d = ((abs(p.x) - 0.041) ** 2 + (p.y + 0.048) ** 2 + (p.z - 1.460) ** 2) / 0.026**2
                release = exp(-d)
                p.x += (0.0014 if p.x > 0 else -0.0014) * release
                p.y -= 0.0012 * release
                p.z -= 0.0004 * release
        pieces[key].data.update()
    seated_ease(pieces["MandarinShirt"], False, arm)
    seated_ease(pieces["Sash"], True, arm)
    slots = [m.name.removeprefix("BL_") for m in body.data.materials]
    keys = ("Tracksuit", "WristWraps", "MandarinShirt", "Sash")
    visible = {
        key: {
            i
            for i, s in enumerate(slots)
            if any(
                key in skin["parts"] and resolve(s, id_) != "InvisibleMask"
                for id_, skin in SPEC["skins"].items()
            )
        }
        for key in keys
    }
    rows = {key: weights(pieces[key]) for key in keys}
    views = [
        ("Idle", 15),
        ("WalkCycle", 6),
        ("WalkCycle", 18),
        *(("LungeAttack", f / 2) for f in range(12, 17)),
        *(("HitReact", f) for f in range(2, 7)),
        ("DefenseBlock", 7),
        ("DefenseBlock", 10),
        ("DefenseBlock", 14),
        ("DefenseBlock", 16),
        *(("DeathSettle", f) for f in range(13, 18)),
        *(("DeathSettle", f) for f in range(21, 28)),
        ("DeathSettle", 30),
        *(("Victory", f) for f in range(7, 17)),
        *(("Victory", f / 2) for f in range(33, 38)),
        ("Victory", 20),
        ("Victory", 22),
        *(("Victory", f / 2) for f in range(46, 51)),
        *(("Victory", f) for f in range(26, 34)),
        *(("Victory", f / 2) for f in range(72, 79)),
        ("Victory", 40),
    ]
    corrections = []
    for iteration in range(8):
        count = {k: 0 for k in keys}
        for clip, frame in views:
            pose(arm, clip, frame)
            deps = bpy.context.evaluated_depsgraph_get()
            leader = BVHTree.FromObject(body, deps)
            transforms = {
                b.name: (b.matrix @ b.bone.matrix_local.inverted()).to_3x3() for b in arm.pose.bones
            }
            for k in keys:
                obj = pieces[k]
                tree = BVHTree.FromObject(obj, deps)
                pairs = leader.overlap(tree)
                map_ids = {j for i, j in pairs if body.data.polygons[i].material_index in visible[k]}
                if not map_ids:
                    continue
                verts = {v for j in map_ids for v in obj.data.polygons[j].vertices}
                pos = coords(obj, True)
                for i in verts:
                    p = Vector(pos[i])
                    near, n, _, dist = leader.find_nearest(p)
                    gap = (p - near).dot(n)
                    if gap >= 0.00082:
                        continue
                    inv = Matrix(((0, 0, 0), (0, 0, 0), (0, 0, 0)))
                    for bone, w in rows[k][i].items():
                        inv += transforms[bone] * w
                    offset = inv.inverted_safe() @ (n * min(0.0056, 0.00115 - gap))
                    check(offset.length < 0.026, f"Unstable LBS on {k} {clip} {frame}")
                    obj.data.vertices[i].co += offset
                    count[k] += 1
                obj.data.update()
        print("Animated edge corrections", iteration, count, flush=True)
        corrections.append(count)
        if not any(count.values()):
            break
    report["motion_fit_passes"] = corrections
    rest(arm)
