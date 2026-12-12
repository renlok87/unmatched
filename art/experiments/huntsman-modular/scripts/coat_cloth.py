"""Simulate the two flared wool panels, then fit actual Idle skinning.
The last body-clearance pass precedes baking and outward solidification. No post-clamp smoothing.
"""

from typing import Tuple
import hashlib
import math
from math import pi, sin, cos
import json

import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

from blender_runtime import GpuBakeSlot
from surfaces import Mesh, Y, lerp, sat, mix, smooth
from tailoring import join, apply, thickness, torso
from lookdev import BASE
from finishes import drape_textures

WORK_DIR = BASE / "work"
NU, NV = 46, 25
SIZE = (NU + 1) * (NV + 1)


def panels():
    pattern = Mesh()
    for s in (1, -1):

        def cut(u, v):
            # Distinct spare cloth at the rear, open fronts and a short centre-back vent.
            t = 1.0 - v
            a = s * lerp(0.090 + 0.274 * t**1.43, pi - 0.009 - 0.026 * t, u)
            # The back is cut on the bias. A few asymmetric gathers under the
            # belt spread into broad diagonal valleys toward a fluted rear vent.
            rear = smooth(1.19, 2.87, abs(a))
            heel = smooth(0.38, 1.0, t)
            vent = smooth(0.80, 1.0, u) * heel
            a -= s * 0.032 * vent
            twist = rear * (0.21 * sin(4.7 * t + 0.39 * s) - 0.11 * t + 0.095 * sin(a * 3.0))
            pleat = (
                sin(13 * (a + twist) + 0.92 * t + 0.22 * s)
                + 0.43 * sin(23 * a - 0.5 + 2.2 * t)
                + 0.21 * cos(32 * a + 3 * t)
            )
            fold = pleat * (0.004 + 0.014 * t) + 0.0035 * sin(32 * a + 6 * t) * v
            fold += rear * (0.008 * sin(7 * a - 4 * t) + 0.017 * sin(6 * a + 0.7 * s + 4.8 * t) * t)
            slope = 0.014 * cos(a) - 0.015 * sin(3 * a) - 0.008 * cos(7 * a + 2.7)
            z = 1.115 - t * (0.608 - slope)
            z += rear * (0.021 * sin(5 * a + 6 * t + 0.72 * s) + 0.017 * sin(13 * a + 2 * t)) * t + 0.021 * vent
            return Vector(
                (
                    (0.198 + 0.152 * t**1.54 + fold) * sin(a) + 0.008 * rear * heel,
                    -0.039 - (0.176 + 0.128 * t**1.35 + fold + 0.019 * rear * t) * cos(a),
                    z,
                )
            )

        pattern.grid(
            NU,
            NV,
            cut,
            "Drape",
            "pelvis",
            False,
            s < 0,
            uv=lambda u, v: ((0.017 if s == 1 else 0.516) + 0.465 * u, 0.023 + 0.954 * v),
        )
    return pattern.build("WoolPattern")


def simulate(scene, body):
    collider = body.copy()
    collider.data = body.data.copy()
    scene.collection.objects.link(collider)
    collider.modifiers.clear()
    b = bmesh.new()
    b.from_mesh(collider.data)
    bmesh.ops.delete(
        b, geom=[v for v in b.verts if v.co.z > 1.27 or v.co.z < 0.22 or abs(v.co.x) > 0.246], context="VERTS"
    )
    b.to_mesh(collider.data)
    b.free()
    collider.modifiers.new("Body collision", "COLLISION")
    bpy.context.view_layer.update()
    collider.collision.thickness_outer = 0.009
    sheet = panels()
    pins = sheet.vertex_groups.new(name="TailorTacks")
    for i in range(NV + 1):
        v = i / NV
        weight = 0.115 + 0.875 * smooth(0.18, 0.98, v) ** 3
        if i >= NV - 1:
            weight = 1.0
        pins.add([c * SIZE + i * (NU + 1) + j for c in (0, 1) for j in range(NU + 1)], weight, "REPLACE")
    cloth = sheet.modifiers.new("Felted hunting wool", "CLOTH")
    config = cloth.settings
    config.quality = 7
    config.mass = 0.38
    config.tension_stiffness = 32.0
    config.compression_stiffness = 28.0
    config.shear_stiffness = 18.0
    config.bending_stiffness = 2.8
    config.air_damping = 3.0
    config.vertex_group_mass = pins.name
    config.pin_stiffness = 12.0
    config.effector_weights.gravity = 0.31
    cloth.collision_settings.use_collision = True
    cloth.collision_settings.distance_min = 0.009
    cloth.collision_settings.collision_quality = 4
    cloth.collision_settings.use_self_collision = False
    cloth.point_cache.frame_start = 1
    cloth.point_cache.frame_end = 17
    before = [v.co.copy() for v in sheet.data.vertices]
    for f in range(1, 18):
        scene.frame_set(f)
        deps = bpy.context.evaluated_depsgraph_get()
        _ = sheet.evaluated_get(deps).data.vertices[0].co.copy()
    apply(sheet, cloth)
    sheet.vertex_groups.clear()
    bpy.data.objects.remove(collider, do_unlink=True)
    delta = [(v.co - q).length for v, q in zip(sheet.data.vertices, before)]
    report = dict(
        modifier="CLOTH",
        collision="COLLISION",
        frames=17,
        vertices=len(delta),
        mean_displacement_mm=sum(delta) / len(delta) * 1000,
        max_displacement_mm=max(delta) * 1000,
    )
    print("Drape:", report, flush=True)
    if not 0.0001 < max(delta) < 0.18:
        raise RuntimeError(report)
    return sheet, report


def transfer(sheet, arm):
    # Open panel fronts follow the corresponding thigh. The rear hangs from the pelvis.
    groups = {}
    for v in sheet.data.vertices:
        p = v.co
        side = "l" if v.index < SIZE else "r"
        thigh = "thigh_" + side
        front = smooth(0.156, -0.085, p.y)
        split = 0.75 + 0.25 * smooth(0.012, 0.110, abs(p.x))
        power = (0.46 + 0.53 * front) * split * smooth(1.010, 0.64, p.z)
        w = mix(torso(p), thigh, power)
        for k, value in w.items():
            if k not in groups:
                groups[k] = sheet.vertex_groups.new(name=k)
            groups[k].add([v.index], value, "REPLACE")
    return armature(sheet, arm)


def armature(sheet, arm):
    mod = sheet.modifiers.new("Armature", "ARMATURE")
    mod.object = arm
    mod.use_deform_preserve_volume = False
    return mod


def live_bvh(obj, upper):
    deps = bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(deps)
    verts = [v.co.copy() for v in ev.data.vertices]
    faces = [
        tuple(p.vertices)
        for p in ev.data.polygons
        if all(0.29 < verts[i].z < upper and abs(verts[i].x) < 0.36 for i in p.vertices)
    ]
    return BVHTree.FromPolygons(verts, faces)


def matrix_at(obj, vert, transforms):
    m = Matrix(((0.0,) * 4,) * 4)
    for g in vert.groups:
        m += transforms[obj.vertex_groups[g.group].name] * g.weight
    return m


def matrices(arm):
    return {b.name: b.matrix @ b.bone.matrix_local.inverted() for b in arm.pose.bones}


def closest(p, tree):
    q, n, idx, dist = tree.find_nearest(p)
    return n, (p - q).dot(n), dist


def clamp_idle(scene, arm, sheet, body, pants):
    arm.data.pose_position = "POSE"
    arm.animation_data.action = bpy.data.actions["Anim_Huntsman_Idle"]
    arm.animation_data.action_slot = arm.animation_data.action.slots[0]
    scene.frame_set(15)
    bpy.context.view_layer.update()
    skin = live_bvh(body, 1.36)
    inside = live_bvh(pants, 1.13)
    trans = matrices(arm)
    mats = [matrix_at(sheet, v, trans) for v in sheet.data.vertices]
    corrections = []
    for iteration in range(10):
        num = 0
        for v, m in zip(sheet.data.vertices, mats):
            pt = m @ v.co
            for tree, min_gap in [(skin, 0.012 if pt.y > 0 else 0.008), (inside, 0.007)]:
                if tree is inside and pt.z > 1.018:
                    continue
                n, d, dist = closest(pt, tree)
                if dist > 0.068 or d >= min_gap:
                    continue
                if n.xy.length < 0.4:
                    continue
                pt += n * (min_gap - d + 0.0004)
                num += 1
            v.co = m.inverted() @ pt
        corrections.append(num)
    sheet.data.update()
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    ev = sheet.evaluated_get(deps)
    measurements = [[], []]
    errors = []
    for v, m, posed in zip(sheet.data.vertices, mats, ev.data.vertices):
        p = posed.co
        n, d, dist = closest(p, skin)
        measurements[int(p.y > 0)].append(d if dist < 0.07 else dist)
        errors.append((m @ v.co - p).length)
    result = dict(
        idle_frame=15,
        iterations=len(corrections),
        nudges=corrections,
        min_idle_body_clearance_mm=[round(min(v) * 1000, 4) for v in measurements],
        evaluated_lbs_error_mm=max(errors) * 1000,
        post_clamp_smoothing=False,
    )
    print("FINAL verified min_idle_body_clearance", result, flush=True)
    if min(measurements[0]) < 0.007 or min(measurements[1]) < 0.0115 or max(errors) > 0.00002:
        raise RuntimeError(result)
    return result


def setup_cycles_gpu(scene):
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"
    prefs.get_devices()
    for d in prefs.devices:
        d.use = d.type == "OPTIX"
    if not any(d.use for d in prefs.devices):
        raise RuntimeError("No OptiX")
    scene.cycles.device = "GPU"


def _bake_hp_to_lp_2k(
    scene: bpy.types.Scene,
    lp_obj: bpy.types.Object,
    hp_obj: bpy.types.Object,
    tag: str,
    res: int = 2048,
    cage_extrusion: float = 0.025,
) -> Tuple[np.ndarray, np.ndarray]:
    """Isolated 2K Cycles OptiX Normal (DirectX) & AO bake from HP onto LP."""
    cache = WORK_DIR / f"huntsman_cloth_bake_{tag}_{res}.npz"
    if cache.exists():
        with np.load(cache) as data:
            return data["nrm"].astype(np.float32), data["ao"].astype(np.float32)
    setup_cycles_gpu(scene)
    scene.cycles.samples = 24
    scene.cycles.use_denoising = False

    # Hide everything except lp_obj & hp_obj for 100% isolated baking
    vis_bkp = {o.name: (o.hide_viewport, o.hide_render) for o in bpy.data.objects}
    for o in bpy.data.objects:
        o.hide_viewport = o not in (lp_obj, hp_obj)
        o.hide_render = o not in (lp_obj, hp_obj)

    orig_mats = list(lp_obj.data.materials)
    orig_mi = [p.material_index for p in lp_obj.data.polygons]

    bmat = bpy.data.materials.new(f"_BakeTmp_{tag}")
    bmat.use_nodes = True
    nt = bmat.node_tree
    tex_node = nt.nodes.new("ShaderNodeTexImage")

    img_nrm = bpy.data.images.new(f"_bk_nrm_{tag}", width=res, height=res, alpha=False, float_buffer=True)
    img_nrm.colorspace_settings.name = "Non-Color"
    img_ao = bpy.data.images.new(f"_bk_ao_{tag}", width=res, height=res, alpha=False, float_buffer=True)
    img_ao.colorspace_settings.name = "Non-Color"

    lp_obj.data.materials.clear()
    lp_obj.data.materials.append(bmat)
    for p in lp_obj.data.polygons:
        p.material_index = 0

    bpy.ops.object.select_all(action="DESELECT")
    hp_obj.select_set(True)
    lp_obj.select_set(True)
    bpy.context.view_layer.objects.active = lp_obj

    with GpuBakeSlot(worker_name=f"huntsman-bake-{tag}", max_slots=2):
        # 1. DirectX Tangent Normal
        tex_node.image = img_nrm
        nt.nodes.active = tex_node
        scene.render.bake.use_selected_to_active = True
        scene.render.bake.cage_extrusion = cage_extrusion
        scene.render.bake.max_ray_distance = cage_extrusion * 3.0
        scene.render.bake.margin = 16
        scene.render.bake.normal_space = "TANGENT"
        scene.render.bake.normal_r = "POS_X"
        scene.render.bake.normal_g = "NEG_Y"  # UE5 DirectX!
        scene.render.bake.normal_b = "POS_Z"
        bpy.ops.object.bake(type="NORMAL")

        # 2. AO
        tex_node.image = img_ao
        nt.nodes.active = tex_node
        bpy.ops.object.bake(type="AO")

    nrm_arr = np.flipud(np.array(img_nrm.pixels[:], dtype=np.float32).reshape(res, res, 4)[..., :3]).copy()
    ao_arr = np.flipud(np.array(img_ao.pixels[:], dtype=np.float32).reshape(res, res, 4)[..., 0]).copy()

    # Restore materials & visibility
    lp_obj.data.materials.clear()
    for m in orig_mats:
        lp_obj.data.materials.append(m)
    for p, mi in zip(lp_obj.data.polygons, orig_mi):
        p.material_index = mi

    for name, (hv, hr) in vis_bkp.items():
        if name in bpy.data.objects:
            bpy.data.objects[name].hide_viewport = hv
            bpy.data.objects[name].hide_render = hr

    bpy.data.images.remove(img_nrm)
    bpy.data.images.remove(img_ao)
    bpy.data.materials.remove(bmat)
    np.savez_compressed(cache, nrm=nrm_arr.astype(np.float16), ao=ao_arr.astype(np.float16))
    print(f"  [Bake2K:{tag}] Baked clean DX Normal & AO ({res}x{res})", flush=True)
    return nrm_arr, ao_arr


def bake_drape(scene, sheet, report):
    hp = sheet.copy()
    hp.data = sheet.data.copy()
    scene.collection.objects.link(hp)
    subdiv = hp.modifiers.new("Worsted high poly", "SUBSURF")
    subdiv.levels = 2
    subdiv.render_levels = 2
    apply(hp, subdiv)
    for v in hp.data.vertices:
        x, y, z = v.co
        angle = math.atan2(x, -y - 0.039)
        relief = (
            0.0012 * sin(62 * angle + 8 * z)
            + 0.00065 * sin(141 * angle + 4 * sin(z * 8))
            + 0.0004 * sin(z * 109 + 34 * angle)
        )
        v.co += v.normal * relief
    hp.data.update()
    digest = hashlib.sha256()
    for o in (sheet, hp):
        digest.update(np.array([v.co[:] for v in o.data.vertices], np.float32).round(4).tobytes())
    key = "Kaftan_v" + digest.hexdigest()[:9]
    nrm, ao = _bake_hp_to_lp_2k(scene, sheet, hp, key, cage_extrusion=0.005)
    report.update(
        bake_resolution=2048,
        device="OPTIX",
        lp_faces=len(sheet.data.polygons),
        hp_faces=len(hp.data.polygons),
        bake_key=key,
        solidify_offset=1.0,
    )
    drape_textures(nrm, ao)
    bpy.data.objects.remove(hp, do_unlink=True)


def border(sheet, arm):
    mesh = Mesh()
    vs = sheet.data.vertices
    for half in (0, 1):
        offset = half * SIZE

        def grid(u, v, bias=0.0067):
            # Bilinear interpolation of the simulated edge, including its skin weights.
            lo = min(NU - 1, int(sat(u) * NU))
            top = min(NV - 1, int(sat(v) * NV))
            a = offset + top * (NU + 1) + lo
            f, g = sat(u) * NU - lo, sat(v) * NV - top

            def value(k):
                p = vs[k]
                w = {sheet.vertex_groups[e.group].name: e.weight for e in p.groups}
                return p.co + p.normal * bias, w

            def at(k):
                p, w = value(k)
                r, z = value(k + 1)
                return p.lerp(r, f), mix(w, z, f)

            p, w = at(a)
            r, z = at(a + NU + 1)
            return p.lerp(r, g), mix(w, z, g)

        # The two leather undertabs share the panel sampling and skin weights.
        # Their sides continue behind the wool, including during wide hip poses.
        def tab(u, t):
            v = 0.95 - t * (0.669 - 0.020 * u)
            edge, skin = grid(0.0, v, 0.0)
            outer, other = grid(0.032, v, -0.014)
            sign = 1 if half == 0 else -1
            inner = Vector((sign * (0.002 + 0.010 * t), edge.y + 0.011, edge.z - 0.003))
            p = inner.lerp(outer, u)
            p.y += 0.003 * sin(t * 8 + u * 8)
            return p, mix(skin, other, u)

        def weight(p, u, v):
            return tab(u, v)[1]

        mesh.grid(
            10, 22, lambda u, v: tab(u, v)[0], "DarkHide", weight, False, half == 0, uv=lambda u, v: (0.27 * u, v)
        )
        for x in (0.0, 0.12):
            mesh.tube([tab(x, v / 28)[0] for v in range(29)], 0.0019, "Seam", lambda p, t: tab(x, t)[1], 5)

        def hem(u, v):
            return tab(u, 0.94 + 0.06 * v)[0] - Y * 0.002

        mesh.grid(16, 3, hem, "Braid", lambda p, u, v: tab(u, 0.94 + 0.06 * v)[1], False, half == 0)
        for idx in range(3):

            def get(x, t):
                if idx == 0:
                    return grid(x * 0.038, t)
                if idx == 1:
                    return grid(1.0 - x * 0.027, t)
                return grid(t, 0.006 + x * 0.049)

            mesh.grid(
                5,
                50,
                lambda u, v: get(u, v)[0],
                "Braid",
                lambda p, u, v: get(u, v)[1],
                False,
                half == 1 if idx == 0 else half == 0,
                uv=lambda u, v: (v * (3 if idx != 2 else 5), u),
            )
            for edge in (0.0, 1.0):
                mesh.tube(
                    [get(edge, i / 50)[0] for i in range(51)], 0.0024, "Seam", lambda p, t: get(edge, t)[1], 6
                )
            for j in range(40 if idx < 2 else 62):
                n = 40 if idx < 2 else 62
                a, ww = get(0.88, (j + 0.07) / n)
                b, wz = get(0.88, (j + 0.64) / n)
                mesh.tube([a, b], 0.0011, "Thread", lambda p, t: mix(ww, wz, t), 4, False, False)
    return mesh.build("CoatTrim", arm)


def kaftan(scene, arm, body, pants, coat):
    arm.data.pose_position = "REST"
    bpy.context.view_layer.update()
    sheet, report = simulate(scene, body)
    deform = transfer(sheet, arm)
    report.update(clamp_idle(scene, arm, sheet, body, pants))
    arm.data.pose_position = "REST"
    sheet.modifiers.remove(deform)
    bpy.context.view_layer.update()
    bake_drape(scene, sheet, report)
    trim = border(sheet, arm)
    thickness(sheet, 0.0044, 1.0)
    # Simple subdivision retains every solved edge, including the clamped hem.
    sub = sheet.modifiers.new("Turned wool edge subdivision", "SUBSURF")
    sub.subdivision_type = "SIMPLE"
    sub.levels = 1
    sub.render_levels = 1
    apply(sheet, sub)
    report["final_subdivision"] = "SIMPLE"
    armature(sheet, arm)
    join([sheet, trim], coat)
    arm.data.pose_position = "POSE"
    scene.frame_set(15)
    (WORK_DIR / "cloth_metrics.json").write_text(json.dumps(report, indent=2))
    return report
