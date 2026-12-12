"""Wearable cotton wrist bandages and a tied cloth sash, simulated over the actual trousers."""

import math
import bpy
import bmesh
import numpy as np
from mathutils import Vector

from studio import (
    SIDES,
    check,
    coords,
    apply,
    bind,
    join,
    mesh,
    uv2,
    preview_material,
    select_faces,
    material,
    bake,
    save_png,
    rgb,
)
from wardrobe import J, DIRECTIONS, clearance
from needlework import Fit, Shell, rest, bisect, borders, thicken, TAU, cc0, normals

V = Vector
sin, cos = math.sin, math.cos


def wraps(body, arm, audit):
    rest(arm)
    preview_material("Wrap", color="#DBCBAF")
    preview_material("CottonEdge", color="#BCAB91")
    pieces = []
    for s, sign in SIDES:
        axis = DIRECTIONS[s]
        origin = J["hand_" + s]

        def region(face):
            p = face.calc_center_median()
            return (
                face.material_index == 1
                and sign * p.x > 0.298
                and p.z > 0.707
                and (p - origin).dot(axis) > -0.182
            )

        obj = select_faces(body, region, "Bandage" + s)
        # Both cuts stay on the wrist side of the metacarpals. Never bisect a thumb.
        bisect(obj, origin - 0.112 * axis, axis, False)
        bisect(obj, origin - 0.001 * axis, axis, True)
        obj.data.materials.clear()
        obj.data.materials.append(material("Wrap"))
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bmesh.ops.subdivide_edges(bm, edges=list(bm.edges), cuts=1, use_grid_fill=True)
        # The transverse cuts cross irregular MetaHuman quads. Even their edge
        # spacing before pushing the wrap out, retaining the source skin weights.
        for _ in range(3):
            boundary = {}
            for v in bm.verts:
                if v.is_boundary:
                    adjacent = [e.other_vert(v).co for e in v.link_edges if e.is_boundary]
                    if len(adjacent) == 2:
                        boundary[v] = v.co.lerp((adjacent[0] + adjacent[1]) * 0.5, 0.41)
            for v, point in boundary.items():
                v.co = point
        bm.normal_update()
        bm.to_mesh(obj.data)
        bm.free()
        obj.data.update()
        loops = borders(obj)
        check(len(loops) == 2, f"Unexpected wrap boundary {s}: {len(loops)}")
        directions = [v.normal.copy() for v in obj.data.vertices]
        for v, direction in zip(obj.data.vertices, directions):
            t = (v.co - origin).dot(axis) + 0.091 * v.co.y
            ridge = 0.5 + 0.5 * math.cos(t * TAU / 0.0175)
            v.co += direction * (0.0039 + 0.00078 * ridge)
        for loop in loops:
            edge = [obj.data.vertices[i] for i in loop]
            t = sum((v.co - origin).dot(axis) for v in edge) / len(edge)
            for v in edge:
                v.co += axis * (t - (v.co - origin).dot(axis))
        for f in obj.data.polygons:
            f.use_smooth = True
        obj.data.update()
        result = clearance(obj, body, arm, "WristWraps")
        check(result["min_idle_body_clearance_mm"] > 2.4, "Wrap pierced before inward thickness")
        audit["clearance"]["WristWraps_" + s] = result
        fit = Fit(obj)
        trim = Shell()
        for loop in borders(obj):
            trim.cord([obj.data.vertices[j].co.copy() for j in loop], 0.00122, 0, fit.at, 8, True)
        # Trace the bias edge of the woven turns on this clone. The bandage itself keeps native weights.
        u = axis.orthogonal().normalized()
        v = axis.cross(u)
        line = []
        for j in range(301):
            a = TAU * j / 50
            normal = u * cos(a) + v * sin(a)
            p = origin + axis * (-0.109 + 0.0175 * j / 50)
            hit, n, _, _ = fit.tree.ray_cast(p + normal * 0.085, -normal, 0.16)
            check(hit is not None, "Wrap edge leaves the wrist")
            line.append(hit + n * 0.00031)
        trim.cord(line, 0.00069, 0, fit.at, 5)
        thicken(obj, 0.0014, False)
        uv2(obj)
        bind(obj, arm)
        join(obj, trim.finish("Edge", ["CottonEdge"], arm))
        pieces.append(obj)
    assembled = join(*pieces)
    assembled.name = assembled.data.name = "SK_BruceLee_WristWraps"
    return assembled


def sash_belt(pants, arm, body):
    # Sample the actual waistband contour, including the left/right shape differences.
    fit = Fit(pants)
    anatomy = Fit(body)
    belt = Shell()
    rings = []
    for j in range(19):
        v = j / 18
        ring = []
        for a in np.arange(100) * TAU / 100:
            d = V((sin(a), -cos(a), 0))
            z = 0.921 + 0.078 * v + 0.004 * sin(a + 0.51) + 0.0025 * sin(2 * a + 5 * v)
            center = V((0, -0.031, min(0.962, z)))
            pt, n, _, _ = fit.tree.ray_cast(center + 0.34 * d, -d, 0.35)
            check(pt is not None, "Cannot conform sash")
            pt.z = z
            layer = 0.008 + 0.0022 * cos(3 * TAU * v + 0.82 * sin(a * 2)) + 0.0014 * sin(a * 8 + 6 * v)
            target = pt + d * layer
            if z > 0.983:
                skin, _, _, _ = anatomy.tree.ray_cast(V((0, -0.031, z)) + 0.206 * d, -d, 0.20)
                check(skin is not None, "No torso inside belt")
                t = min(1, (z - 0.983) / 0.015)
                target = target.lerp(skin + d * 0.010, t * t * (3 - 2 * t))
            ring.append(target)
        rings.append(ring)

    def at(p):
        return anatomy.at(p) if p.z > 0.973 else fit.at(p)

    belt.loft(rings, 0, at, caps=False)
    for ring in (rings[0], rings[-1]):
        belt.cord(ring, 0.0025, 0, at, 6, True)
    knot = fit.front(0.069, 0.953, 0.036)
    # Seat the underside of the tied knot on the belt, clear of the trouser front.
    start = len(belt.pts)
    belt.button(knot, (0.036, 0.022, 0.028), 0, fit.at, n=24)
    for j in range(3):
        line = [
            knot + V((0.012 * (j - 1) + 0.009 * sin(a), -0.026 * cos(a), 0.028 * sin(a)))
            for a in np.arange(36) * TAU / 36
        ]
        belt.cord(line, 0.0062, 0, fit.at, 9, True)
    for p in belt.pts[start:]:
        p.y = min(p.y, fit.front(p.x, min(0.975, p.z), 0.007).y)
        if p.z > 0.973:
            p.y = min(p.y, anatomy.front(p.x, p.z, 0.01).y)
    return belt.finish("WaistKnot", ["SashCotton"], arm), knot


def relax_woven_rows(tails, start, nx, ny):
    """Constrain compressed warp and weft along the simulated folds before the clearance pass."""
    shape = (2, ny + 1, nx + 1, 3)
    original = start.reshape(shape)
    points = coords(tails).reshape(shape)
    for cloth, ref in zip(points, original):
        # Keep the two pinned rows fixed. Do not let a loose end tuck inside the waistband.
        mean = cloth.mean(axis=1)
        for _ in range(3):
            mean[2:-1] = (mean[1:-2] + 2 * mean[2:-1] + mean[3:]) * 0.25
        for j in range(2, ny + 1):
            step = ref[j, :, 2].mean() - ref[j - 1, :, 2].mean()
            mean[j, 2] = mean[j - 1, 2] + np.clip(mean[j, 2] - mean[j - 1, 2], step * 1.02, step * 0.89)
            mean[j, 0] = np.clip(mean[j, 0], mean[j - 1, 0] + step * 0.29, mean[j - 1, 0] - step * 0.29)
            mean[j, 1] = np.clip(mean[j, 1], mean[j - 1, 1] + step * 0.48, mean[j - 1, 1] - step * 0.48)
            delta = cloth[j] - cloth[j].mean(axis=0)
            u = np.linspace(-0.5, 0.5, nx + 1)
            # Suppress only collapsed cells, preserving the drape and diagonal bias.
            cloth[j, :, 0] = mean[j, 0] + 0.033 * u + np.clip(delta[:, 0] - 0.033 * u, -0.001, 0.001)
            cloth[j, :, 1] = (
                mean[j, 1] + np.clip(delta[:, 1], -0.003, 0.003) + 0.0011 * np.sin(6 * u + 0.28 * j)
            )
            cloth[j, :, 2] = (
                mean[j, 2] + 0.009 * u * (j / ny) ** 3 + 0.31 * np.clip(delta[:, 2], -0.002, 0.002)
            )
    tails.data.vertices.foreach_set("co", points.ravel())
    tails.data.update()


def cloth(pants, body, arm, knot, audit):
    scene = bpy.context.scene
    scene.frame_set(1)
    rest(arm)
    pts = []
    faces = []
    uv = []
    pins = []
    nx, ny = 10, 31
    for side in (1, -1):
        off = len(pts)
        for j in range(ny + 1):
            t = j / ny
            for k in range(nx + 1):
                u = k / nx
                a = side * (0.020 + (0.042 if side > 0 else 0.023) * t) + (u - 0.5) * 0.035
                b = -0.013 - 0.004 * side - 0.058 * t - 0.0018 * sin(1.4 * TAU * u + 4 * t)
                z = -0.006 - (0.237 if side > 0 else 0.170) * t + 0.011 * (u - 0.5) * t**3
                pts.append(knot + V((a, b, z)))
                if j < 2:
                    pins.append(len(pts) - 1)
                if k and j:
                    i = off + j * (nx + 1) + k
                    faces.append((i - nx - 2, i - 1, i, i - nx - 1))
                    uv.extend(
                        [
                            ((u - 1 / nx) * 0.42 + 0.5 * (side < 0), t - 1 / ny),
                            ((u - 1 / nx) * 0.42 + 0.5 * (side < 0), t),
                            (u * 0.42 + 0.5 * (side < 0), t),
                            (u * 0.42 + 0.5 * (side < 0), t - 1 / ny),
                        ]
                    )
    tails = mesh("SilkSash", pts, faces, ["SashWeave"], uv=uv)
    group = tails.vertex_groups.new(name="Knot")
    group.add(pins, 1, "REPLACE")
    collider = pants.modifiers.new("Waist and thighs", "COLLISION")
    pants.collision.thickness_outer = 0.004
    mod = tails.modifiers.new("Drape", "CLOTH")
    cfg = mod.settings
    cfg.quality = 12
    cfg.mass = 0.082
    cfg.tension_stiffness = 36
    cfg.compression_stiffness = 31
    cfg.shear_stiffness = 23
    cfg.bending_stiffness = 0.58
    cfg.air_damping = 4
    cfg.vertex_group_mass = group.name
    cfg.pin_stiffness = 1
    mod.collision_settings.use_collision = True
    mod.collision_settings.distance_min = 0.0035
    mod.collision_settings.collision_quality = 5
    mod.collision_settings.use_self_collision = True
    # The solver applies a collision radius on both adjacent pieces of 3.5 mm fabric.
    mod.collision_settings.self_distance_min = 0.00128
    scene.frame_start = 1
    scene.frame_end = 38
    mod.point_cache.frame_start = 1
    mod.point_cache.frame_end = 38
    start = coords(tails).copy()
    for frame in range(1, 39):
        scene.frame_set(frame)
        bpy.context.view_layer.update()
        deps = bpy.context.evaluated_depsgraph_get()
        tails.evaluated_get(deps).data.vertices[0].co.copy()
    apply(tails, mod)
    pants.modifiers.remove(collider)
    change = np.linalg.norm(coords(tails) - start, axis=1)
    check(0.002 < change.max() < 0.30, "Cloth simulation missing or unstable")
    audit["cloth"] = {
        "solver": "Blender CLOTH + COLLISION",
        "frames": [1, 38],
        "pins": len(pins),
        "max_displacement_mm": round(float(change.max() * 1000), 4),
    }
    print("Sash simulation", audit["cloth"], flush=True)
    relax_woven_rows(tails, start, nx, ny)
    fit = Fit(pants)
    bm = bmesh.new()
    bm.from_mesh(tails.data)
    for _ in range(5):
        bmesh.ops.smooth_vert(
            bm,
            verts=[v for v in bm.verts if not v.is_boundary],
            factor=0.38,
            use_axis_x=True,
            use_axis_y=True,
            use_axis_z=True,
        )
    bm.normal_update()
    bm.to_mesh(tails.data)
    bm.free()
    # Final clamp. No smoothing follows either the trouser or the skin constraint.
    for vert in tails.data.vertices:
        p = vert.co
        panel, _, _, _ = fit.tree.ray_cast(V((p.x, -0.41, p.z)), V((0, 1, 0)), 0.55)
        if panel is not None:
            p.y = min(p.y, panel.y - 0.009)
    tails.data.update()
    rows = [fit.at(p.co) for p in tails.data.vertices]
    bind(tails, arm, rows)
    audit["clearance"]["Sash"] = clearance(tails, body, arm, "Sash")
    check(audit["clearance"]["Sash"]["min_idle_body_clearance_mm"] > 6.9, "Sash clearance")
    # One-sided bake, then outward 1.4 mm hem. No averaging after the final solve.
    hp = tails.copy()
    hp.data = tails.data.copy()
    bpy.context.scene.collection.objects.link(hp)
    subs = hp.modifiers.new("Drape HP", "SUBSURF")
    subs.levels = 2
    subs.subdivision_type = "SIMPLE"
    apply(hp, subs)
    for v in hp.data.vertices:
        v.co += v.normal * (0.00022 * sin(530 * v.co.x + 18 * v.co.z))
    hp.data.update()
    maps, name = bake(tails, hp, 0, "Sash", cage=0.0011, samples=16, world_maps=False)
    audit["bakes"].append(name)
    bpy.data.objects.remove(hp, do_unlink=True)
    normal = maps["normal_dx"]
    normal[normal[:, :, 2] < 0.72] = [0.5, 0.5, 1.0]
    normal[:, :, :2] += 0.34 * (cc0("cotton", "NormalDX", repeats=6)[:, :, :2] - 0.5)
    save_png("Sash_Normal_DX", normals(normal))
    save_png("Sash_AO", np.maximum(0.52, maps["ao"]))
    tint = cc0("cotton", "Color", repeats=6).mean(2)
    save_png("Sash_BC", rgb("cotton") * (tint / tint.mean())[:, :, None])
    save_png("Sash_Roughness", cc0("cotton", "Roughness", repeats=6))
    preview_material("SashWeave", "Sash")
    thicken(tails, 0.0014)
    uv2(tails)
    return bind(tails, arm)


def sash(pants, body, arm, audit):
    rest(arm)
    preview_material("SashCotton", color="cotton")
    belt, knot = sash_belt(pants, arm, body)
    tails = cloth(pants, body, arm, knot, audit)
    join(belt, tails)
    belt.name = belt.data.name = "SK_BruceLee_Sash"
    return belt
