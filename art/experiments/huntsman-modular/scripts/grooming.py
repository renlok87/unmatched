"""Guide-driven hair cards and fur. All guide points come from Blender Essentials.
Rows in the atlas are strands from roots (bottom) to tapered flyaways (top).
"""

import math
import json
import random
from pathlib import Path

import bpy
import bmesh
import numpy as np
from PIL import Image, ImageDraw
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from scipy.ndimage import gaussian_filter

from surfaces import Mesh, X, Y, Z, TAU, smooth, lerp, interp, cubic, material

BASE = Path(__file__).resolve().parents[1]
BIBLE = json.loads((BASE / "contract/character_breakdown.json").read_text())
LIB = Path(BIBLE["hair_library"]["asset_blend"])
NODES = ["Generate Hair Curves", "Curl Hair Curves", "Frizz Hair Curves"]
TEXTURES = BASE / "textures"
HAIR = "T_Huntsman_Strand"
RNG = random.Random(171230)
SHADE = random.Random(1717)


def evaluated_guides(surface, name, density, length, radius, frizz):
    """Run an actual hair modifier stack. Keep the graph and its emitter for inspection."""
    if not LIB.is_file():
        raise FileNotFoundError(LIB)
    need = [x for x in NODES if x not in bpy.data.node_groups]
    if need:
        with bpy.data.libraries.load(str(LIB), link=False) as (src, dest):
            if not set(need).issubset(src.node_groups):
                raise RuntimeError("Install the Blender 5.2 Essentials hair library")
            dest.node_groups = need
    curves = bpy.data.hair_curves.new("Guides_" + name)
    curves.surface = surface
    guide = bpy.data.objects.new("Guides_" + name, curves)
    bpy.context.scene.collection.objects.link(guide)
    graph = bpy.data.node_groups.new("Huntsman_" + name, "GeometryNodeTree")
    for direction in ("INPUT", "OUTPUT"):
        graph.interface.new_socket("Geometry", in_out=direction, socket_type="NodeSocketGeometry")
    out = graph.nodes.new("NodeGroupOutput")
    src = graph.nodes.new("GeometryNodeObjectInfo")
    src.inputs["Object"].default_value = surface
    gen, curl, noise = [graph.nodes.new("GeometryNodeGroup") for _ in NODES]
    for i, node in enumerate((gen, curl, noise)):
        node.node_tree = bpy.data.node_groups[NODES[i]]
        node.location.x = 260 * (i + 1)
    out.location.x = 1080
    graph.links.new(src.outputs["Geometry"], gen.inputs["Hair Surface"])
    gen.inputs["Surface Source"].default_value = "Input"
    gen.inputs["Hair Length"].default_value = length
    gen.inputs["Control Points"].default_value = 9
    gen.inputs["Density"].default_value = density
    graph.links.new(gen.outputs[0], curl.inputs[0])
    curl.inputs["Factor"].default_value = 0.82
    curl.inputs["Radius"].default_value = radius
    curl.inputs["Frequency"].default_value = 1.85
    graph.links.new(curl.outputs[0], noise.inputs[0])
    noise.inputs["Factor"].default_value = 0.62
    noise.inputs["Distance"].default_value = frizz
    graph.links.new(noise.outputs[0], out.inputs[0])
    guide.modifiers.new("Windswept", "NODES").node_group = graph
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    strands = guide.evaluated_get(deps).data
    coords = [Vector(p.vector) for p in strands.attributes["position"].data]
    result = [
        coords[c.first_point_index : c.first_point_index + c.points_length]
        for c in strands.curves
        if c.points_length > 2
    ]
    if len(result) < 20:
        raise RuntimeError(f"{name} generated only {len(result)} guides")
    for ob in (surface, guide):
        ob.hide_render = True
        ob.hide_set(True)
        ob.hide_viewport = True
    print(f"  {name}: {len(result)} evaluated {NODES} guides", flush=True)
    RNG.shuffle(result)
    return result


def emitter(body, name, include):
    bm = bmesh.new()
    bm.from_mesh(body.data)
    delete = [f for f in bm.faces if f.material_index != 0 or not include(f.calc_center_median(), f.normal)]
    bmesh.ops.delete(bm, geom=delete, context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    data = bpy.data.meshes.new("EMIT_" + name)
    bm.to_mesh(data)
    bm.free()
    obj = bpy.data.objects.new("EMIT_" + name, data)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def deviation(guide, t):
    return interp(guide, t) - lerp(guide[0], guide[-1], t)


def strand_atlas(guides):
    """Eight independent locks in one atlas. The last two carry sparse flyaways."""
    w, h = 2048, 2048
    canvas = Image.new("LA", (w, h))
    draw = ImageDraw.Draw(canvas)
    rng = random.Random(917)
    # Each column gets a distinct wave, stochastic clump length and cross-grain.
    for col in range(8):
        count = (146, 122, 94, 78, 54, 44, 38, 24)[col]
        for k in range(count):
            guide = rng.choice(guides)
            rel = rng.uniform(-1, 1)
            wave = rng.uniform(-0.18, 0.18)
            reach = rng.uniform(0.73, 0.997) - abs(rel) ** 1.5 * 0.10
            emergence = rng.uniform(0.003, 0.065) + 0.037 * abs(rel)
            if k < count // 6:
                reach *= rng.uniform(0.55, 0.92)
            freq = rng.uniform(1.2, 1.65)
            phase = col * 0.95 + rng.uniform(-0.16, 0.16)
            width = rng.uniform(1.05, 2.02) if col < 6 else rng.uniform(1.05, 1.65)
            tone = rng.uniform(0.45, 0.95) if k < count * 0.86 else rng.uniform(0.66, 1.0)
            points = []
            for i in range(65):
                t = i / 64
                offset = (
                    0.74 * rel * (1.0 - 0.56 * t**2)
                    + wave * t
                    + 0.105 * math.sin(phase + t * TAU * freq)
                    + 9.5 * deviation(guide, t).x
                    + 0.026 * math.sin(k + t * 13.5)
                )
                xx = (col + 0.5) * 256 + 119 * min(0.97, max(-0.97, offset))
                yy = h - 1 - int((h - 2) * lerp(emergence, reach, t))
                points.append((round(xx), yy))
                if i:
                    tone_v = tone * (0.72 + 0.11 * math.sin(phase + 7 * t + 0.8) + 0.19 * t)
                    draw.line(
                        points[-2:],
                        fill=(min(255, int(240 * tone_v)), 255),
                        width=max(1, round(width * (1.0 - t**3))),
                    )
    raw = np.array(canvas).astype(np.float32) / 255
    luma, alpha = raw[..., 0], raw[..., 1]
    # Dilate the shading beneath transparent pixels to avoid a black fringe at mip borders.
    diffuse = np.where(alpha > 0, luma, gaussian_filter(luma, 2.0) / np.maximum(0.05, gaussian_filter(alpha, 2.0)))
    diffuse = 0.32 + 0.79 * gaussian_filter(diffuse, 0.61)
    alpha = gaussian_filter(alpha, 0.59)
    # Preserve coverage when the atlas is sampled from a distant board camera.
    # Only the two innermost locks carry a soft, dense nap behind the flyaways.
    ty, tx = np.mgrid[0:h, 0:w].astype(np.float32)
    t = 1.0 - ty / h
    column = np.floor(tx / 256)
    side = np.abs((tx % 256 - 128) / 128 - 0.06 * np.sin(column * 1.29 + 8.0 * t))
    taper = 0.70 - 0.31 * t**2
    root = 1.0 - np.clip((side - taper + 0.20) / 0.21, 0.0, 1.0)
    root *= np.clip((1.0 - t) * 6.0, 0.0, 1.0) * np.clip(t * 35, 0.0, 1.0)
    # Diagonal fibre groups retain individual occlusion even on the denser
    # clumps. Reserve column zero for the undercoat, keep free ends broken.
    phase = tx * 0.202 + column * 5.0 + 1.8 * np.sin(11 * t + column) + 1.2 * np.cos(16 * t + 0.07 * tx)
    fleck = 0.13 * np.cos(phase) + 0.083 * np.sin(phase * 2.1) + 0.06 * np.cos(phase * 0.48)
    ridge = np.maximum(0.0, np.sin(phase * 1.14)) ** 3
    root *= np.clip((0.88 - t) * 3.6, 0.0, 1.0)
    alpha = np.maximum(
        alpha, root * np.choose(np.minimum(column, 2).astype(np.int32), [0.85, 0.46, 0.0]) * (0.93 + fleck)
    )
    alpha = np.clip((1.035 + 0.075 * ridge) * alpha, 0.0, 1.0)
    diffuse = np.clip(diffuse * (0.976 + 0.79 * fleck + 0.079 * ridge), 0.0, 1.0)
    dirs = np.gradient(gaussian_filter(luma, 0.84))
    dx, dy = np.clip(-dirs[1] * 2.1, -0.73, 0.73), np.clip(dirs[0] * 1.8, -0.52, 0.52)
    nz = np.sqrt(np.maximum(0.05, 1.0 - dx * dx - dy * dy))
    maps = {
        "RGBA": np.stack((diffuse, diffuse * 0.992, diffuse * 0.979, alpha), -1),
        "Normal_DX": np.stack((0.5 + 0.5 * dx, 0.5 + 0.5 * dy, 0.5 + 0.5 * nz), -1),
        "Roughness": np.clip(0.85 - 0.39 * diffuse, 0.36, 0.85),
        "AO": 0.58 + 0.42 * diffuse,
    }
    for name, array in maps.items():
        Image.fromarray(np.clip(array * 255 + 0.5, 0, 255).astype(np.uint8)).save(
            TEXTURES / (HAIR + "_" + name + ".png")
        )


def dye_ramp(tree, slot, tint):
    """The same per-lock root pigment and fine grey guard hairs as in UE."""
    uv = tree.nodes.new("ShaderNodeUVMap")
    uv.uv_map = "UVTile"
    sep = tree.nodes.new("ShaderNodeSeparateXYZ")
    tree.links.new(uv.outputs["UV"], sep.inputs[0])
    dye = tree.nodes.new("ShaderNodeValToRGB")
    tree.links.new(sep.outputs["X"], dye.inputs[0])
    ramp = dye.color_ramp

    def dye_value(strength, silver=0.0):
        return tuple(a * strength + silver * b for a, b in zip(tint, (0.94, 0.91, 0.86))) + (1.0,)

    ramp.elements[0].color = dye_value(0.38)
    ramp.elements.new(0.66).color = dye_value(1.36)
    ramp.elements.new(0.82).color = dye_value(1.62)
    ramp.elements[3].color = dye_value(1.81, 0.20 if slot in ("Beard", "Hair") else 0.0)
    root = tree.nodes.new("ShaderNodeMapRange")
    root.inputs["To Min"].default_value = 0.55
    root.inputs["To Max"].default_value = 1.23
    tree.links.new(sep.outputs["Y"], root.inputs["Value"])
    comb = tree.nodes.new("ShaderNodeVectorMath")
    comb.operation = "SCALE"
    tree.links.new(dye.outputs["Color"], comb.inputs[0])
    tree.links.new(root.outputs[0], comb.inputs["Scale"])
    return comb.outputs[0]


def strand_material(slot):
    m = material(slot)
    m.use_nodes = True
    tree = m.node_tree
    bs = tree.nodes.get("Principled BSDF")
    tex = tree.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(str(TEXTURES / (HAIR + "_RGBA.png")), check_existing=True)
    mix = tree.nodes.new("ShaderNodeMixRGB")
    mix.blend_type = "MULTIPLY"
    mix.inputs[0].default_value = 1
    from lookdev import color, linear

    tint = [v / 0.57 for v in linear(color(slot, "classic"))]
    tree.links.new(dye_ramp(tree, slot, tint), mix.inputs[2])
    tree.links.new(tex.outputs["Color"], mix.inputs[1])
    tree.links.new(mix.outputs[0], bs.inputs["Base Color"])
    tree.links.new(tex.outputs["Alpha"], bs.inputs["Alpha"])
    bs.inputs["Roughness"].default_value = 0.65
    return m


def lock(
    mesh,
    slot,
    controls,
    normal,
    width,
    col,
    guide,
    segments=7,
    amplitude=0.55,
    twist=0.0,
    bind="head",
    pigment=None,
):
    """A transported ribbon following a comb spline with the native curve's residual curl."""
    phase = RNG.random() * TAU
    r = controls[0]
    # Salt and pepper varies in connected groups of follicles. Dense dark
    # roots, occasional fine silver strands concentrated at chin and temple.
    whorl = 0.52 * math.sin(242 * r.x + 88 * r.y + 19 * r.z) + 0.48 * math.sin(470 * r.z + 191 * r.y + 78 * r.x)
    tone = 0.415 + 0.135 * whorl + SHADE.uniform(-0.209, 0.209)
    if slot == "Beard":
        probability = 0.104 + 0.054 * whorl + 0.039 * smooth(0.029, 0.067, abs(r.x))
        if SHADE.random() < probability:
            tone = SHADE.uniform(0.815, 0.907)
            width *= 0.58
    if slot == "Hair":
        if SHADE.random() < 0.03 + 0.055 * smooth(0.044, 0.071, abs(r.x)):
            tone = SHADE.uniform(0.789, 0.888)
            width *= 0.62
    if slot == "Fur":
        tone = 0.47 + 0.225 * whorl + SHADE.uniform(-0.21, 0.21)
    if slot in ("Brow", "Lash"):
        tone = 0.17 + 0.29 * SHADE.random()
    if slot in ("Hair", "Beard") and pigment is None and col < 2:
        col = 2 if col == 0 else 3
    if slot == "Fur" and col < 2:
        col += 2
    if slot == "Brow":
        col = min(6, col + 1)
    tone = min(0.999, max(0.012, tone)) if pigment is None else pigment
    old = None
    centers = []
    for i in range(segments + 1):
        t = i / segments
        residual = deviation(guide, t) * amplitude * math.sin(math.pi * t)
        pt = cubic(controls, t) + residual
        if slot == "Hair" and pt.z > 1.857:
            # Retain the crown volume but prevent long guard hairs from arching
            # away from the rest of the lock at the occipital turn.
            pt.z = 1.857 + 0.046 * math.tanh((pt.z - 1.857) / 0.046)
        centers.append(pt)
    # Smooth the tangent at the crown before moving the ribbon frame. Do not
    # disturb anchoring or the taper. Each lock still follows its own guide.
    if segments > 6:
        repeats = 5 if slot == "Hair" and segments >= 17 else 3 if slot == "Hair" and segments >= 12 else 1
        for _ in range(repeats):
            centers[1:-1] = [0.26 * p + 0.48 * q + 0.26 * r for p, q, r in zip(centers, centers[1:], centers[2:])]
    row = []
    for i, pt in enumerate(centers):
        t = i / segments
        tangent = (centers[min(i + 1, segments)] - centers[max(i - 1, 0)]).normalized()
        n = normal(t) if callable(normal) else normal
        lateral = tangent.cross(n).normalized()
        if old is not None and lateral.dot(old) < 0:
            lateral.negate()
        if old is not None:
            lateral = (old * 0.48 + lateral * 0.52).normalized()
        if lateral.length < 0.4:
            lateral = tangent.orthogonal().normalized()
        old = lateral
        roll = twist * math.sin(t * math.pi * 1.3 + phase)
        lateral = math.cos(roll) * lateral + math.sin(roll) * tangent.cross(lateral)
        # A narrow insertion into the skin and a separate tapered tip. The same UV
        # atlas carries staggered emergence and hundreds of distinct shaft lengths.
        ramp = (0.015 + 0.184 * smooth(0, 0.29, t)) * (1.0 - 0.94 * t**3)
        half = width * (ramp + 0.285 * math.sin(math.pi * t) ** 0.62)
        w = bind(pt, t) if callable(bind) else bind
        row.append(tuple(mesh.vert(pt + a * half * lateral, w) for a in (-1, 1)))
        if i:
            u0, u1 = (col + 0.007) / 8, (col + 0.993) / 8
            v0, v1 = 0.002 + 0.996 * (i - 1) / segments, 0.002 + 0.996 * t
            mesh.fibre_uv.update((j, tone) for j in range(len(mesh.uvs), len(mesh.uvs) + 4))
            mesh.face((*row[-2], row[-1][1], row[-1][0]), slot, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)])


def comb_scalp(guides, eye, centre, cap, bvh):
    """Radial comb on the occiput, swept-back parting and layered temple waves."""
    mesh = Mesh()
    rng = random.Random(718)
    z0, y0 = eye.z, centre.y + 0.008
    count = 0
    # Comb the temple hair outwards and the top hair back over the parietal ridge.
    # The long curves run past the ear, so the upper and lower whorls overlap.
    y0 = -0.029
    for strands in guides[:1690]:
        r = strands[0]
        x, y, z = abs(r.x), r.y - y0, r.z - z0
        sign = -1 if r.x < 0 else 1
        angle = math.atan2(x / 0.086, -y / 0.108)
        if cap and z > 0.064:
            continue
        if not cap and z > 0.058 and r.y < 0.017 and x < 0.074:
            # The longitudinal overcomb owns the upper front and the parting.
            continue
        if angle < 0.92 and z < 0.067:
            continue
        if angle < 1.17 and z < 0.032:
            continue
        if angle < 1.24 and z < 0.002:
            continue
        end_angle = min(math.pi + 0.06, angle + 0.18 + 0.88 * math.exp(-((angle / 1.11) ** 2)))
        end_angle += rng.uniform(-0.065, 0.065) + 0.04 * math.sin(angle * 9.0 + sign)
        if angle < 1.3:
            end_angle = max(end_angle, 1.13)
        back = smooth(1.17, 2.1, end_angle)
        lateral = Vector((sign * math.sin(end_angle), -math.cos(end_angle), 0))
        tangent = lateral.cross(Z)
        phase = math.sin(angle * 21 + 14 * z + sign * 0.68)
        amp = rng.uniform(0.006, 0.015)
        layer = rng.uniform(0.007, 0.022) * (0.71 if cap else 1)
        tiplength = rng.uniform(0.092, 0.190) + 0.018 * back + 0.016 * math.sin(10 * end_angle + sign)
        if rng.random() < 0.24:
            tiplength *= 0.53
        wave = tangent * (0.016 * phase) + lateral * amp

        def ring(a, h, depth):
            scale = math.sqrt(max(0.01, 1.0 - (max(0, h - 0.014) / 0.111) ** 2))
            return Vector(
                (sign * 0.086 * scale * math.sin(a), y0 - 0.108 * scale * math.cos(a), z0 + h)
            ) + depth * Vector((sign * math.sin(a), -math.cos(a), 0))

        normal = Vector((r.x / 0.086, y / 0.106, max(0, z - 0.014) / 0.100)).normalized()
        if z > 0.049 and not cap:
            # Short rise from the actual follicle, then flow over the crown in broad waves.
            sweep = Vector((sign * 0.8 * max(0, 1.3 - angle), 0.65, -0.018))
            tan = (sweep - normal * sweep.dot(normal)).normalized()
            mid = ring((angle + end_angle) * 0.5, min(0.109, z + 0.013), layer * 0.65)
            mid += normal * layer * 0.48
            if angle > 1.65:
                mid = ring(angle + 0.08, max(0.052, z - 0.012), layer * 1.01) + Z * 0.010
            ctrl = [
                r - normal * 0.003,
                r + tan * 0.019 + normal * (0.006 + layer * 0.26),
                mid,
                ring(end_angle - 0.15, 0.055, layer * 1.21),
                ring(end_angle - 0.05, 0.019, layer) + wave * 0.35,
            ]
            ns = lambda t: normal.lerp(lateral, smooth(0.03, 0.57, t)).normalized()
        else:
            ctrl = [
                r - normal * 0.002,
                r + normal * (layer * 0.66) + Y * 0.008 - Z * 0.018,
                ring(end_angle - 0.045, z - 0.043, layer) + wave * 0.35,
            ]
            ns = lambda t: normal.lerp(lateral, t).normalized()
        z_start = ctrl[-1].z - z0
        end = min(-tiplength, z_start - 0.060)
        tip = ring(end_angle + 0.115, end, layer + 0.006) + wave * 0.65
        # Slight S-curves separate the long locks over the shoulder.
        curl = tangent * (0.006 + 0.007 * math.sin(phase * 2.3 + sign))
        ctrl += [
            ring(end_angle + 0.054, lerp(z_start, end, 0.21), layer + 0.004) - wave * 0.40,
            ring(end_angle + 0.092, lerp(z_start, end, 0.43), layer + 0.012) + wave * 0.56 + curl,
            ring(end_angle + 0.131, lerp(z_start, end, 0.72), layer + 0.011) + wave * 0.77 - curl,
            tip - tangent * 0.018 * phase + lateral * rng.uniform(-0.009, 0.010),
        ]
        lock(
            mesh,
            "Hair",
            ctrl,
            ns,
            rng.uniform(0.0045, 0.0112),
            rng.randrange(7),
            strands,
            (17 if len(ctrl) > 7 else 13),
            0.38,
            0.29,
        )
        count += 1
    if not cap:
        # One continuous comb direction from the actual frontal scalp over
        # the crown. Sampling the MHC head along meridians keeps the root-to-
        # tip order intact instead of laying crossing shells on the parting.
        def hairline(x):
            temple = smooth(0.036, 0.082, abs(x))
            return (
                0.057
                + 0.0065 * math.sin(60 * x + 0.44) ** 2
                - 0.038 * temple**1.38
                + 0.0012 * math.sin(188 * x + 0.7)
                + 0.0013 * math.sin(359 * x)
            )

        # A radial parameterisation avoids the hard transition from horizontal
        # to vertical at the temporal ridge. Trace every lock on the actual head
        # starting from the hairline. Tufts share a root fan and a swept crest.
        pivot = Vector((0.0, -0.024, z0 + 0.009))
        for group in range(23):
            x0 = lerp(-0.071, 0.071, (group + 0.4) / 23.0)
            seed = math.sin(group * 2.137 + 0.8)
            side = math.tanh((x0 - 0.031) / 0.011)
            lift = rng.uniform(0.023, 0.036) + 0.003 * seed
            spread = 0.048 + 0.014 * seed
            angle = rng.uniform(-0.3, 0.34) + group * 0.43
            for j in range(34):
                q = (j + rng.random()) / 34.0 - 0.5
                x = x0 + q * 0.0104
                h = hairline(x) + rng.uniform(0.0005, 0.0081) + 0.004 * abs(q) + 0.0032 * seed
                r, n, _, _ = bvh.ray_cast(Vector((x, -0.32, z0 + h)), Y, 0.335)
                if r is None or n.y > -0.018:
                    continue
                a = r - pivot
                theta = math.atan2(a.z / 0.111, -a.y / 0.108)
                phi = math.atan2(a.x / 0.086, math.hypot(a.z / 0.111, a.y / 0.108))
                temple = smooth(0.027, 0.071, abs(x))
                volume = lift * (1 - 0.37 * temple) * (0.96 - 0.36 * abs(q)) + 0.0028 * math.sin(7 * q + angle)
                variation = angle + 0.59 * q
                points = [r - n * 0.0011]
                normals = [n]
                for k in range(1, 18):
                    t = k / 17.0
                    wave = math.sin(math.pi * t)
                    # The central part drifts far to the side, twists slightly
                    # over the ridge and disappears into the rear growth.
                    arc = lerp(theta, 3.07, t) + 0.061 * wave * math.sin(6 * t + variation)
                    path = phi + wave * (0.35 * side - 0.14) * (0.74 - 0.47 * temple)
                    path += wave * (0.111 * math.sin(8.0 * t + variation) + 0.061 * seed)
                    path += 0.077 * math.sin(math.pi * 2.18 * t) * side
                    dx, dy, dz = math.sin(path), -math.cos(path) * math.cos(arc), math.cos(path) * math.sin(arc)
                    ray = Vector((dx * 0.086, dy * 0.108, dz * 0.111)).normalized()
                    hit, _, _, _ = bvh.ray_cast(pivot + ray * 0.238, -ray, 0.209)
                    if hit is None:
                        raise ValueError("Crown guide missed the skull")
                    normal = Vector((dx / 0.086, dy / 0.108, dz / 0.111)).normalized()
                    tuft = (
                        volume
                        + 0.0047 * math.sin(13 * t + variation)
                        + 0.0018 * math.sin(23 * t + variation + 0.41 * q)
                    )
                    lift_here = tuft * smooth(0.0, 0.22, t) * (1.0 - 0.55 * smooth(0.58, 1.0, t))
                    points.append(hit + normal * lift_here)
                    normals.append(normal)
                last = points[-1]
                fall = rng.uniform(0.111, 0.152) + spread * 0.48
                points.extend(
                    [
                        last + Y * 0.009 - Z * 0.035 + side * X * 0.007,
                        last + Y * (0.020 + 0.003 * seed) - Z * (0.02 + 0.5 * fall) + X * (0.016 * seed),
                        last + Y * 0.013 - Z * fall - X * (0.012 * seed),
                    ]
                )
                normals += 3 * [normals[-1]]
                col = rng.randrange(1, 4) if j < 18 else rng.randrange(2, 7)
                width = rng.uniform(0.0049, 0.0098)
                tint = 0.41 + 0.14 * seed + 0.12 * math.cos(q * 5.73) + rng.uniform(-0.095, 0.096)
                if j == 14 and group % 3 == 1:
                    tint = 0.856
                    width *= 0.38
                lock(
                    mesh,
                    "Hair",
                    points,
                    lambda t: interp(normals, t).normalized(),
                    width,
                    col,
                    rng.choice(guides),
                    29,
                    0.24,
                    0.31,
                    pigment=tint,
                )
                count += 1
        # Short free locks at the recession and parting interrupt the regular
        # crown silhouette. A few tips fall down in front of the temple.
        for sign in (-1, 1):
            for i in range(7):
                h = 0.05 - 0.0037 * i
                for j in range(12):
                    q = (j + rng.random()) / 12.0
                    x = sign * (0.042 + i * 0.0042 + 0.006 * q)
                    p, n, _, _ = bvh.ray_cast(Vector((x, -0.32, z0 + h + 0.006 * q)), Y, 0.33)
                    if p is None:
                        continue
                    phase = math.sin(4.88 * i + 0.77 * sign)
                    crest = p + n * 0.005 + Z * (0.005 + 0.003 * phase) + X * sign * 0.007
                    mid = Vector(
                        (sign * (0.077 + 0.011 * q), -0.078 - 0.010 * phase, z0 + 0.026 + 0.007 * phase - 0.003 * i)
                    )
                    fin = Vector(
                        (sign * (0.084 + 0.012 * q), -0.081 + 0.009 * phase, z0 - 0.030 - 0.008 * i - 0.016 * q)
                    )
                    shift = Vector((sign * 0.004, -0.005 * phase, 0.0))
                    controls = [
                        p - n * 0.001,
                        p.lerp(crest, 0.51) + Z * 0.003,
                        crest,
                        mid,
                        mid.lerp(fin, 0.28) + shift,
                        mid.lerp(fin, 0.63) - shift * 0.78,
                        fin,
                    ]
                    lock(
                        mesh,
                        "Hair",
                        controls,
                        (X * sign - Y).normalized(),
                        rng.uniform(0.0014, 0.0037),
                        rng.randrange(2, 7),
                        rng.choice(guides),
                        15,
                        0.18,
                        0.33,
                    )
                    count += 1
        # A distinct fine transition band. Vellus hairs emerge from the same
        # scalp and gradually change into longer tapered temple wisps.
        for i in range(1440):
            x = rng.uniform(-0.074, 0.074)
            side = 1 if x > 0 else -1
            temple = smooth(0.044, 0.071, abs(x))
            depth = rng.random()
            h = hairline(x) - 0.0054 + 0.014 * depth + 0.0014 * math.sin(906 * x)
            p, n, _, _ = bvh.ray_cast(Vector((x, -0.32, z0 + h)), Y, 0.323)
            if p is None or n.y > -0.026:
                continue
            shift = Vector(
                (
                    0.006 * math.tanh((x + 0.018) / 0.02) + 0.003 + 0.001 * side,
                    0.004 + 0.018 * temple,
                    0.022 - 0.026 * temple,
                )
            )
            tangent = (shift - n * n.dot(shift)).normalized()
            length = (0.011 + 0.038 * depth) * rng.uniform(0.71, 1.32)
            q = p + tangent * length * 0.61 + n * rng.uniform(0.0017, 0.0036)
            tip = p + tangent * length + n * 0.0036 + Y * (0.003 + length * 0.17) + X * 0.001 * math.sin(151 * x)
            lock(
                mesh,
                "Hair",
                [p - n * 0.00026, p.lerp(q, 0.42) + n * 0.00024, q, tip],
                n,
                (0.00048 + 0.0019 * depth) * rng.uniform(0.7, 1.33),
                rng.randrange(2, 8),
                rng.choice(guides),
                7,
                0.095,
                0.11,
            )
            count += 1
    # Locks around the ears and flyaways connecting the sideburn to the temple.
    for sign in (-1, 1):
        for i in range(239):
            dz = rng.uniform(0.003, 0.046)
            x = sign * rng.uniform(0.066, 0.081)
            p, n, _, _ = bvh.ray_cast(Vector((x, -0.33, z0 + dz)), Y, 0.31)
            if p is None:
                continue
            mid = Vector((sign * rng.uniform(0.080, 0.095), p.y + 0.008, z0 + dz - 0.038))
            end = Vector(
                (sign * rng.uniform(0.083, 0.114), p.y + rng.uniform(0.018, 0.059), z0 - rng.uniform(0.079, 0.172))
            )
            ripple = Vector((sign * 0.007, 0.008 * math.sin(250 * x), 0))
            lock(
                mesh,
                "Hair",
                [p - n * 0.001, mid, mid.lerp(end, 0.32) + ripple, mid.lerp(end, 0.74) - ripple, end],
                (0.70 * sign * X - Y).normalized(),
                rng.uniform(0.002, 0.0047),
                rng.randrange(1, 7),
                rng.choice(guides),
                9,
                0.32,
                0.31,
            )
            count += 1
    # The brushed underlayer uses a true fan of long, overlapping cards, each
    # rooted on an Essentials guide behind the temporal arch. Follow the neck
    # without straight vertical streaks or a visible shelf above the collar.
    for side in (-1, 1):
        for i in range(156):
            a = lerp(1.03, math.pi + 0.038, (i + rng.random()) / 156.0)
            sign = side
            angle = a + 0.036 * math.sin(a * 12)
            layer = rng.uniform(0.003, 0.013)
            h0 = 0.064 if cap else 0.076
            nominal = ring(a, h0, 0.0)
            point, n, _, _ = bvh.find_nearest(nominal)
            if point is None:
                continue
            phase = a * 18 + side
            u = Vector((side * math.sin(a), -math.cos(a), 0))
            k = u.cross(Z)
            spread = 0.005 * math.sin(phase)
            length = (
                rng.uniform(0.099, 0.147) + 0.021 * smooth(1.18, 2.2, a) + 0.019 * math.sin(16 * a + 0.53 * side)
            )
            ctrl = [
                point - n * 0.001,
                ring(angle, h0 - 0.031, layer),
                ring(angle + 0.063, 0.001, layer + 0.004) - k * spread,
                ring(angle + 0.132, -0.043, layer + 0.004) + k * spread,
                ring(angle + 0.112, -0.071, layer + 0.006) + k * (0.005 + spread),
                ring(angle + 0.147, -length * 0.84, layer + 0.009) - k * spread,
                ring(angle + 0.141, -length, layer + 0.012) + k * spread,
            ]
            lock(
                mesh,
                "Hair",
                ctrl,
                u,
                rng.uniform(0.010, 0.018),
                i % 2,
                rng.choice(guides),
                15,
                0.22,
                0.18,
                pigment=rng.uniform(0.13, 0.48),
            )
            count += 1
    # Wind turns the outer locks behind the temple. Each tuft has a shared
    # root, a swaying crest, and loose tips peeling away at different heights.
    # The short version stops before the collar. The full version brushes it.
    for sign in (-1, 1):
        locks = 10 if cap else 16
        fibres = 13 if cap else 17
        for i in range(locks):
            u = (i + 0.35 + rng.uniform(-0.20, 0.20)) / locks
            theta = lerp(1.047, 3.09, u)
            height = rng.uniform(0.025, 0.049) if cap else rng.uniform(0.048, 0.079)
            turn = rng.uniform(0.105, 0.344)
            wind = math.sin(8.0 * theta + 0.7 * sign)
            turn += 0.099 * wind
            reach = lerp(0.096, 0.142, u) + 0.019 * math.cos(16 * theta + sign) + rng.uniform(-0.014, 0.017)
            if not cap:
                reach += 0.037 + 0.018 * math.sin(theta * 10.0)
            forward = smooth(1.55, 1.04, theta)
            depth = 0.017 + 0.007 * math.cos(theta * 18.0) + (0.006 if cap else 0.012)
            base = rng.uniform(0.155, 0.52)
            sway = rng.uniform(0.044, 0.093)
            # Adjacent locks have different planes and lengths but flow with
            # the same part. The last cards of each group form fine flyaways.
            for j in range(fibres):
                s = (j + rng.random()) / fibres - 0.5
                a = theta + s * 0.172
                ray = Vector((sign * math.sin(a), -math.cos(a), 0))
                seed = Vector((0, y0, z0 + height + 0.018 * s))
                root, n, _, _ = bvh.ray_cast(seed + ray * 0.23, -ray, 0.226)
                if root is None:
                    continue
                sweep = turn + 0.05 * math.sin(5 * s)
                extent = reach + rng.uniform(-0.012, 0.015) + s * 0.026 * wind
                tuft = depth - 0.010 * abs(s) + 0.005 * math.sin(s * 6 + theta * 4.5)
                lift = tuft + 0.001 * forward
                ctrl = [
                    root - 0.0012 * n,
                    root + 0.008 * n + 0.006 * Y - 0.011 * Z,
                    ring(a + 0.07, lerp(height, 0.012, 0.69), tuft * 0.73),
                    ring(a + sweep * 0.66 + sway * 0.62, 0.003, tuft + 0.005),
                    ring(a + sweep + sway, -0.030, tuft + 0.004),
                    ring(a + sweep * 0.81, -0.35 * extent, tuft + 0.006),
                    ring(a + sweep * 0.45 - sway, -0.58 * extent, lift + 0.010),
                    ring(a + sweep * 0.67, -0.74 * extent, lift + 0.010),
                    ring(a + sweep * 1.12 + sway, -0.88 * extent, lift + 0.012),
                    ring(a + sweep * 1.22 + sway * 1.5, -extent, lift + 0.003 + wind * 0.011),
                ]
                strand = rng.choice(guides)

                def normal(t):
                    v = a + sweep * math.sin(t * 1.6)
                    return Vector((sign * math.sin(v), -math.cos(v), 0.13 * (1.0 - t))).normalized()

                thick = j < fibres - 4
                col = rng.randrange(0, 4) if thick else rng.randrange(5, 8)
                tint = min(0.89, base + 0.33 * math.cos(s * 5.0) ** 2 + rng.uniform(0.01, 0.092))
                width = rng.uniform(0.0069, 0.0107) if thick else rng.uniform(0.0014, 0.003)
                lock(mesh, "Hair", ctrl, normal, width, col, strand, 18, 0.27, 0.4, pigment=tint)
                count += 1
    if not cap:
        # Split the locks over the linen scarf, blending their lower third
        # onto the neck so they stay on the shoulder when the gaze turns.
        for side in (-1, 1):

            def inherit(p, t):
                q = smooth(0.034, 0.174, z0 - p.z)
                return {"head": 1.0 - 0.76 * q, "neck_01": 0.41 * q, "spine_03": 0.35 * q}

            for group in range(21):
                angle = lerp(1.022, 2.97, (group + 0.5) / 21.0)
                phase = math.sin(5.16 * group + side * 0.72)
                curl = math.cos(2.4 * group - side * 0.43)
                h = 0.049 + 0.023 * math.sin(2.3 * group)
                tint = rng.uniform(0.22, 0.51)
                taper = 0.202 + 0.014 * phase + 0.027 * curl - 0.010 * math.sin(6.0 * angle)
                for j in range(15):
                    span = (j + rng.random()) / 15.0 - 0.5
                    a = angle + 0.126 * span
                    ray = Vector((side * math.sin(a), -math.cos(a), 0))
                    p = Vector((0, y0, z0 + h + 0.017 * span))
                    root, n, _, _ = bvh.ray_cast(p + ray * 0.229, -ray, 0.224)
                    if root is None:
                        continue
                    width = 0.012 * math.cos(span * 4.0) + 0.0042 * phase
                    reach = taper + 0.018 * span + rng.uniform(-0.019, 0.019)
                    drift = 0.075 * curl + 0.041 * math.sin(6.0 * span)

                    def around(level, depth, angle_shift):
                        theta = a + angle_shift + drift
                        r = 0.088 + depth + width
                        return Vector(
                            (side * r * math.sin(theta), -0.025 - (r + 0.023) * math.cos(theta), z0 - level)
                        )

                    points = [
                        root - n * 0.001,
                        root + 0.008 * n + Y * 0.006 - Z * 0.018,
                        around(0.011, 0.014, 0.075),
                        around(0.039, 0.016, 0.17 * curl + 0.062),
                        around(0.071, 0.013, 0.037 - 0.121 * phase),
                        around(0.101, 0.030, -0.058 - 0.127 * curl),
                        around(0.122, 0.044, 0.107 * phase),
                        around(reach * 0.764, 0.048, 0.103 + 0.116 * curl),
                        around(reach * 0.901, 0.047, 0.068 - 0.124 * phase),
                        around(reach, 0.046 + 0.009 * phase, -0.048 + 0.194 * curl),
                    ]
                    tx = tint + 0.121 * math.cos(span * 4.32) + rng.uniform(-0.06, 0.07)
                    thick = j < 12
                    lock(
                        mesh,
                        "Hair",
                        points,
                        ray,
                        rng.uniform(0.0077, 0.0129) if thick else 0.0019,
                        rng.randrange(0, 4) if thick else rng.randrange(5, 8),
                        rng.choice(guides),
                        17,
                        0.28,
                        0.42,
                        inherit,
                        pigment=tx,
                    )
                    count += 1
    return mesh, count


def comb_beard(guides, brow_guides, bvh, eye):
    mesh = Mesh()
    rng = random.Random(1701)

    def front(x, z):
        hit = bvh.ray_cast(Vector((x, -0.35, z + eye.z)), Y, 0.31)[0]
        if hit is None:
            raise ValueError(f"Missed face at {x, z}")
        return hit

    whiskers = 0
    for g in guides[:1920]:
        r = g[0]
        x, dz = abs(r.x), r.z - eye.z
        if x > 0.083 or r.y > -0.050 or dz < -0.116:
            continue
        if x < 0.032 and dz > -0.089:
            continue
        if x < 0.019 and dz > -0.094:
            continue
        sign = -1 if r.x < 0 else 1
        a = smooth(0.025, 0.08, x)
        n = Vector((a * sign, -1.0 + a * 0.53, 0)).normalized()
        length = rng.uniform(0.047, 0.089) - 0.003 * a
        length = min(length, 0.169 + dz - 0.022 * a + rng.uniform(-0.006, 0.006))
        if length < 0.009:
            continue
        # Shape the cheek locks towards the jawline. Flow from the jaw to a split point.
        seed = math.sin(188 * r.x + dz * 56)
        phase = math.sin(251 * r.x + dz * 28)
        bulge = rng.uniform(0.007, 0.018)
        root = r - n * 0.0016
        tip = r - Z * length + n * (0.008 + 0.51 * bulge)
        tip.y = min(tip.y, lerp(-0.153, -0.084, a) + rng.uniform(-0.012, 0.005))
        tip.x -= sign * length * (0.16 + 0.18 * a)
        tip.x += 0.004 * phase
        wave = Vector((0.0076 * phase, -0.0061 * seed, 0))
        a1 = r.lerp(tip, 0.23) + n * (bulge * 0.52) + wave * 0.6
        a2 = r.lerp(tip, 0.54) + n * bulge - wave * 0.63
        a3 = r.lerp(tip, 0.81) + n * 0.009 + wave * 0.5
        lock(
            mesh,
            "Beard",
            [root, a1, a2, a3, tip],
            n,
            rng.uniform(0.0032, 0.0085),
            rng.randrange(7),
            g,
            11,
            0.26,
            0.25,
        )
        whiskers += 1
    # Overlapping chevrons, chin centre and long sideburns with finer flyaways.
    for sign in (-1, 1):
        for i in range(158):
            x = rng.uniform(0.001, 0.037)
            z = -0.095 - rng.uniform(0.002, 0.014)
            p = front(x * sign, z)
            q = Vector((sign * (0.007 + 0.77 * x), -0.157 - 0.003 * math.cos(190 * x), eye.z - 0.128))
            tip = Vector(
                (
                    sign * (0.004 + 0.8 * x),
                    -0.145 + rng.uniform(-0.008, 0.006),
                    eye.z - 0.168 + x * 0.35 + rng.uniform(-0.008, 0.005),
                )
            )
            lock(
                mesh,
                "Beard",
                [p + Y * 0.001, p.lerp(q, 0.48) - Y * 0.008, q, q.lerp(tip, 0.54) - X * sign * 0.005, tip],
                -Y,
                rng.uniform(0.003, 0.0085),
                rng.randrange(6),
                rng.choice(guides),
                10,
                0.20,
                0.25,
            )
        # Run the first millimetres down the actual philtrum before curling
        # out. A perpendicular first span would point an unlit edge at camera.
        for i in range(9):
            u = (i + 0.23) / 9.0
            wave = math.sin(13.0 * u + 0.79 * sign)
            for j in range(33):
                t = (j + rng.random()) / 33.0
                x = 0.00028 + 0.0176 * u + 0.0022 * t + rng.uniform(-0.0015, 0.0015)
                h = 0.0549 + 0.0057 * u + 0.0071 * t + 0.00086 * wave
                p = front(sign * x, -h)
                a = front(sign * (x + 0.0019), -h - 0.0019) - Y * 0.0004
                b = front(sign * (x + 0.0041), -h - 0.0034) - Y * (0.0024 + 0.0007 * t)
                camber = 0.0039 * wave + 0.0013 * sign
                drift = 0.002 * math.sin(t * 5.0 + 8 * u) + rng.uniform(-0.0013, 0.0013)
                crest = Vector((sign * (x + 0.007 + 0.002 * u), -0.1554 + camber - 0.0032 * t, eye.z - h - 0.0057))
                outer = Vector(
                    (
                        sign * (0.018 + 0.017 * u + 0.009 * t),
                        -0.158 + 0.005 * u + camber + drift,
                        eye.z - 0.071 - 0.006 * u - 0.006 * t,
                    )
                )
                fall = 0.001 + 0.016 * u + 0.008 * t + 0.0021 * wave + rng.uniform(-0.0018, 0.0018)
                end = outer + Vector((sign * (0.0075 + drift), 0.010 - 0.006 * wave, -fall))
                q = outer.lerp(end, 0.46) - Y * 0.002 + X * sign * 0.0017
                col = rng.randrange(2, 8)
                pigment = min(0.89, rng.uniform(0.235, 0.525) + 0.135 * wave + 0.17 * t)
                if j in (17, 27):
                    pigment = 0.854
                lock(
                    mesh,
                    "Beard",
                    [p + Y * 0.00113, a + Y * 0.00048, b, crest, outer, q, end],
                    (0.28 * sign * X - Y).normalized(),
                    rng.uniform(0.00145, 0.00367),
                    col,
                    rng.choice(guides),
                    13,
                    0.13,
                    0.17,
                    pigment=pigment,
                )
        # Directional short growth underneath the longer sweep, including
        # broken tips at the Cupid's bow. The active lip stays visible.
        for i in range(184):
            x = rng.uniform(0.0003, 0.021)
            u = x / 0.021
            h = 0.0554 + 0.0049 * u + rng.uniform(0.0012, 0.0066)
            p = front(sign * x, -h)
            a = front(sign * (x + 0.002), -h - 0.0026) - Y * 0.0012
            b = front(sign * (x + 0.005), -h - 0.0055) - Y * 0.0048
            tip = b + Vector((sign * (0.0066 + 0.006 * u), -0.0015, -0.002 - 0.006 * u))
            lock(
                mesh,
                "Beard",
                [p + Y * 0.0005, a, b, tip],
                -Y,
                rng.uniform(0.0022, 0.0048),
                rng.randrange(4),
                rng.choice(guides),
                7,
                0.057,
                0.24,
                pigment=rng.uniform(0.249, 0.53),
            )
        # A twisted, continuous crest over the shorter philtrum hairs.
        # Carry the centre across the midline by a few millimetres so the
        # two sides interlock. Ends roll under the cheek and fan into the beard.
        for i in range(11):
            band = (i + 0.35) / 11.0
            curl = math.sin(i * 3.9 + sign)
            tint = 0.395 + 0.135 * curl + 0.034 * sign
            for j in range(21):
                r = (j + rng.random()) / 21.0 - 0.5
                x = 0.014 * band - 0.0032 + r * 0.004
                h = 0.0561 + 0.008 * band + 0.0018 * curl + 0.0039 * r
                scale = 0.0097 * band + 0.0038 * curl + 0.00079 * sign
                p = front(sign * x, -h)
                a = front(sign * (x + 0.0035), -h - 0.0027) - Y * 0.003
                crest = Vector(
                    (
                        sign * (0.007 + 0.009 * band),
                        -0.167 - 0.0024 * curl - 0.0027 * r,
                        eye.z - 0.0653 - 0.0061 * band - 0.0056 * r + 0.0012 * sign,
                    )
                )
                mid = Vector(
                    (
                        sign * (0.024 + 0.011 * band + 0.005 * r),
                        -0.163 + 0.004 * curl,
                        eye.z - 0.0682 - scale - 0.0087 * r,
                    )
                )
                tip = Vector(
                    (
                        sign * (0.040 + 0.009 * band + 0.007 * r),
                        -0.148 + 0.0039 * curl,
                        eye.z - 0.096 - 0.008 * curl - 0.0047 * sign + rng.uniform(-0.008, 0.006),
                    )
                )
                arc = mid.lerp(tip, 0.46) - Y * (0.007 - 0.004 * curl) + X * sign * 0.0031
                finish = tip + X * sign * 0.003 + Y * 0.006 - Z * 0.004
                pigment = tint + rng.uniform(-0.128, 0.189) + 0.058 * math.cos(6 * r)
                if j == 7 and i % 4 == 0:
                    pigment = 0.85
                lock(
                    mesh,
                    "Beard",
                    [p + Y * 0.0007, a, a.lerp(crest, 0.54) - Y * 0.002, crest, mid, arc, tip, finish],
                    (0.22 * sign * X - Y).normalized(),
                    rng.uniform(0.0025, 0.0056),
                    rng.randrange(1, 6),
                    rng.choice(guides),
                    14,
                    0.21,
                    0.29,
                    pigment=pigment,
                )
        for i in range(100):
            x = rng.uniform(0.070, 0.078)
            p = front(sign * x, rng.uniform(-0.026, 0.014))
            q = front(sign * (x - 0.003), -0.045)
            end = front(sign * (x - 0.011), -0.069)
            n = Vector((sign, -0.64, 0)).normalized()
            lock(
                mesh,
                "Beard",
                [p, p.lerp(q, 0.45) + n * 0.012, q + n * 0.012, end + n * 0.012],
                n,
                rng.uniform(0.003, 0.009),
                rng.randrange(7),
                rng.choice(guides),
                9,
                0.30,
                0.24,
            )
        # Short, independently rooted beard hairs blend the longer cards with
        # bare skin. Their length increases toward the mandibular angle.
        for _ in range(564):
            x = rng.uniform(0.026, 0.073)
            depth = rng.random()
            z = (
                -0.063
                + 0.044 * smooth(0.027, 0.073, x)
                + rng.uniform(-0.005, 0.012)
                - 0.032 * depth
                + 0.0031 * math.sin(237 * x + sign * 2.0)
            )
            # At the outer cheek move the follicle inward until the face, never empty space.
            while x > 0.025 and bvh.ray_cast(Vector((sign * x, -0.35, z + eye.z)), Y, 0.31)[0] is None:
                x -= 0.0015
            r = front(sign * x, z)
            rot = smooth(0.035, 0.08, x)
            n = Vector((sign * rot, -1.0 + 0.48 * rot, 0)).normalized()
            h = rng.uniform(0.004, 0.014) + 0.026 * depth
            a = r + n * 0.0032 - Z * h * 0.21
            b = r + n * (0.004 + 0.006 * depth) - Z * h * 0.58
            tip = r + n * 0.011 + h * Vector((-sign * 0.21, -0.08, -1.0))
            lock(
                mesh,
                "Beard",
                [r - n * 0.0007, a, b, tip],
                n,
                rng.uniform(0.00076, 0.00285),
                rng.randrange(1, 7),
                rng.choice(guides),
                6,
                0.13,
                0.24,
            )
        # Directional undercoat follows the jaw. Overlap at the chin prevents
        # the scarf showing through silhouette-scale gaps in the longer locks.
        for i in range(150):
            u = (i + rng.random()) / 150.0
            x = 0.0002 + 0.071 * u
            side = smooth(0.018, 0.072, x)
            n = Vector((sign * side, -1.0 + 0.59 * side, 0.0)).normalized()
            z = -0.103 + 0.052 * side + rng.uniform(-0.005, 0.004)
            root = front(sign * x, z)
            track = math.sin(222 * x + sign * 0.64)
            mid = Vector((sign * (x + 0.003 * side), -0.154 + 0.042 * side, eye.z + z - 0.018))
            mid += n * (0.004 + 0.0028 * track)
            tip = Vector(
                (
                    sign * (0.002 + 0.80 * x),
                    -0.144 + 0.028 * side,
                    eye.z - 0.167 + 0.031 * side + rng.uniform(-0.003, 0.003),
                )
            )
            curl = Vector((sign * 0.004 * track, -0.005, 0))
            ctrl = [root + Y * 0.001, mid, mid.lerp(tip, 0.46) + curl, mid.lerp(tip, 0.72) - curl * 0.18, tip]
            lock(
                mesh,
                "Beard",
                ctrl,
                n,
                rng.uniform(0.0067, 0.0103),
                i % 2,
                rng.choice(guides),
                10,
                0.21,
                0.28,
                pigment=0.24 + 0.09 * track,
            )
        # A compact fan below the lip and tapering, curled chin clusters.
        for i in range(160):
            x = rng.uniform(0.0002, 0.0275)
            z = rng.uniform(-0.105, -0.092) + 0.004 * (1.0 - smooth(0.002, 0.015, x))
            if x > 0.020:
                z += 0.006
            p = front(sign * x, z)
            d = rng.uniform(0.006, 0.027)
            mid = p + Vector((sign * 0.002, -0.006, -0.24 * d))
            tip = p + Vector((-sign * 0.002, -0.011, -d))
            lock(
                mesh,
                "Beard",
                [p + Y * 0.00065, mid, tip],
                -Y,
                rng.uniform(0.0012, 0.0039),
                rng.randrange(1, 7),
                rng.choice(guides),
                6,
                0.16,
                0.23,
            )
        for clump in range(16):
            x = 0.001 + 0.0041 * clump
            side = smooth(0.025, 0.064, x)
            z = -0.103 + 0.050 * side + 0.003 * math.sin(clump * 3.0 + sign)
            phase = rng.uniform(-1.0, 1.0)
            length = rng.uniform(0.050, 0.070) + 0.017 * side
            n = Vector((sign * side * 0.84, -1 + 0.41 * side, -0.06)).normalized()
            lateral = n.cross(Z)
            for j in range(14):
                span = j / 13.0 - 0.5
                root = front(sign * (x + 0.004 * span), z + rng.uniform(-0.007, 0.0035))
                depth = 0.007 * math.cos(phase * 3) + 0.003 * math.sin(7 * span)
                top = Vector((sign * (x + 0.008 * side + 0.007 * span), -0.161 + 0.044 * side, eye.z + z - 0.016))
                top += n * (0.0025 + depth)
                tip = Vector(
                    (
                        sign * (0.008 + 0.71 * x + 0.009 * side),
                        -0.149 + 0.036 * side,
                        eye.z + z - length + 0.013 * side + 0.003 * span,
                    )
                )
                tip += n * depth * 0.52 + lateral * (0.007 * phase + 0.004 * span)
                v = top.lerp(tip, 0.42) + n * 0.009 + lateral * 0.007 * phase
                a = top.lerp(tip, 0.74) + n * 0.008 - lateral * 0.006 * phase
                lock(
                    mesh,
                    "Beard",
                    [root + Y * 0.001, top, v, a, tip],
                    n,
                    rng.uniform(0.0021, 0.0041),
                    rng.randrange(1, 7),
                    rng.choice(guides),
                    14,
                    0.22,
                    0.24,
                )
        # A final thin veil follows the mass of the jaw rather than taking
        # the whole width of each lock. The free ends cross in loose tufts.
        for i in range(255):
            t = rng.random()
            x = 0.001 + 0.057 * t
            side = smooth(0.019, 0.06, x)
            p = front(x * sign, -0.100 + 0.048 * side + rng.uniform(-0.004, 0.005))
            n = Vector((sign * side, -1.0 + 0.57 * side, -0.08)).normalized()
            across = Z.cross(n)
            twist = math.sin(267 * x + sign * 0.8) + rng.uniform(-0.35, 0.35)
            a = Vector((sign * (x + 0.005 * side), -0.162 + 0.044 * side, eye.z - 0.111 + 0.040 * side))
            a += n * rng.uniform(0.004, 0.011) + across * (0.004 * twist)
            d = Vector((sign * (x * 0.74 + 0.002), -0.154 + 0.037 * side, eye.z - 0.167 + 0.031 * side))
            b = a.lerp(d, 0.34) + n * 0.004 + across * 0.004 * twist
            c = a.lerp(d, 0.77) + n * 0.002 - across * 0.004 * twist
            end = d + Vector((0.006 * twist, 0.002, rng.uniform(-0.010, 0.008)))
            lock(
                mesh,
                "Beard",
                [p + Y * 0.001, p.lerp(a, 0.52) - Y * 0.003, a, b, c, end],
                n,
                rng.uniform(0.0009, 0.0021),
                rng.randrange(3, 7),
                rng.choice(guides),
                14,
                0.32,
                0.18,
            )
        # Distinct S-shaped locks. The darker, finer hairs separate adjacent
        # spirals and the last bright filaments escape from their outer crest.
        for i in range(7):
            u = (i + 0.45) / 7.0
            phase = math.sin(i * 4.837 + sign * 1.58)
            a = smooth(0.36, 1.0, u)
            turn = (1.0 if (i + sign) % 3 else -1.0) * sign
            bend = (0.0043 + 0.0031 * abs(phase)) * turn
            for j in range(29):
                band = (j + rng.uniform(-0.4, 0.4)) / 29.0 - 0.5
                x = 0.00075 + 0.056 * u + 0.0084 * band
                z = -0.091 + 0.041 * a + rng.uniform(-0.0023, 0.0019)
                root = front(sign * x, z)
                n = Vector((sign * 0.47 * a, -1.0, -0.084)).normalized()
                outward = 0.016 * math.cos(2.24 * band) + 0.004 * phase
                y = -0.167 + 0.034 * a + 0.006 * math.sin(1.93 * i + sign)
                crest = Vector((sign * (x + 0.006 * a), y, eye.z + z - 0.017)) + n * outward * 0.59
                base = Vector(
                    (
                        sign * (0.005 + 0.80 * x),
                        y + 0.006,
                        eye.z - 0.17 + 0.030 * a + 0.008 * phase + 0.004 * band + rng.uniform(-0.0039, 0.0039),
                    )
                )
                swing = crest.lerp(base, 0.31) + X * bend + n * (outward + 0.004)
                trough = crest.lerp(base, 0.61) - X * bend * 0.66 + n * (outward + 0.006 * phase)
                tip = crest.lerp(base, 0.85) - X * bend * 0.65 + n * (outward * 0.52)
                controls = [
                    root + Y * 0.001,
                    root.lerp(crest, 0.48) - Y * 0.005,
                    crest,
                    swing,
                    trough,
                    tip,
                    base + X * bend * 0.36,
                ]
                dye = rng.uniform(0.255, 0.465) + 0.247 * math.cos(6.0 * band) + 0.067 * phase
                if j in (9, 14, 17) and (i + j) % 2:
                    dye = 0.843 + rng.uniform(0.0, 0.055)
                w = rng.uniform(0.0024, 0.0044)
                lock(
                    mesh,
                    "Beard",
                    controls,
                    n,
                    w if dye < 0.8 else w * 0.4,
                    rng.randrange(1, 6),
                    rng.choice(guides),
                    14,
                    0.21,
                    0.26,
                    pigment=max(0.12, dye),
                )
        # Fine directional brow strands and separate upper lashes.
        for i in range(224):
            t = (i + rng.random()) / 224
            x = 0.0078 + 0.048 * t
            z = (
                0.0054
                + 0.0098 * math.sin(t * math.pi * 0.76)
                + rng.uniform(-0.0026, 0.0034) * (1.25 - 0.67 * t)
                + 0.0006 * sign
            )
            bend = lerp(0.004, 0.014, smooth(0, 0.67, t)) * (1 - 0.21 * t)
            base = front(sign * x, z) - Y * 0.00048
            end = front(sign * (x + bend), z + 0.0051 - 0.0074 * t) - Y * 0.00105
            lock(
                mesh,
                "Brow",
                [base, (base + end) * 0.5 - Y * 0.00088 + Z * 0.00065, end],
                -Y,
                0.0021 - 0.0012 * t,
                rng.randrange(0, 4),
                rng.choice(brow_guides),
                4,
                0.08,
                0.12,
            )
        for i in range(40):
            t = i / 39
            x = 0.0349 + (t - 0.5) * 0.025
            z = 0.0005 + 0.0027 * math.sin(t * math.pi)
            base = front(sign * x, z)
            end = base + Vector((sign * (t - 0.2) * 0.0026, -0.0026 - 0.0012 * t, 0.0016 * t))
            lock(
                mesh,
                "Lash",
                [base, (base + end) * 0.5 - Z * 0.0004, end],
                -Y + Z * 0.95,
                0.0016,
                rng.randrange(4, 8),
                rng.choice(brow_guides),
                3,
                0.06,
                0.12,
            )
    if whiskers < 140:
        raise RuntimeError("Too few beard roots")
    return mesh, whiskers


def build_grooms(body, arm, lm):
    eye = Vector(lm["eye_mid"])
    centre = Vector(lm["head_center"])

    def scalp(p, n):
        x, y, z = abs(p.x), p.y - centre.y, p.z - eye.z
        crown = z > 0.056 + 0.005 * math.sin(p.x * 60)
        neck = y > 0.008 and z > -0.057
        side = x > 0.056 and y > -0.036 and z > -0.024
        return crown or neck or side

    def beard(p, n):
        x = abs(p.x)
        z = p.z - eye.z
        return (
            -0.125 < z < -0.064 + 0.045 * smooth(0.028, 0.074, x) + 0.003 * math.sin(p.x * 371.0)
            and p.y < -0.032
            and x < 0.079
            and n.y < 0.25
            and (x > 0.029 or z < -0.092)
        )

    def brows(p, n):
        return p.y < -0.095 and 0.009 < abs(p.x) < 0.063 and 0.007 < p.z - eye.z < 0.023 and n.y < 0

    g = evaluated_guides(emitter(body, "Crown", scalp), "Crown", 33500, 0.145, 0.0056, 0.0036)
    beard_g = evaluated_guides(emitter(body, "Beard", beard), "Beard", 158000, 0.052, 0.0038, 0.0026)
    brow_g = evaluated_guides(emitter(body, "Brow", brows), "Brow", 122000, 0.011, 0.00065, 0.0003)
    strand_atlas(g + beard_g)
    bm = bmesh.new()
    bm.from_mesh(body.data)
    bvh = BVHTree.FromBMesh(bm)
    bm.free()
    mats = {k: strand_material(k) for k in ("Hair", "Beard", "Brow", "Lash", "Fur")}
    counts = {}
    for part, cap in (("HairBare", False), ("HairUnderCap", True)):
        mesh, count = comb_scalp(g, eye, centre, cap, bvh)
        ob = mesh.build("SK_Huntsman_" + part, arm, materials=mats)
        ob.hide_render = cap
        ob.hide_set(cap)
        counts[part] = count
    beard_mesh, count = comb_beard(beard_g, brow_g, bvh, eye)
    beard_mesh.build("SK_Huntsman_Beard", arm, materials=mats)
    counts.update(
        beard=count,
        chin=316 + 320 + 448,
        jaw_veil=510,
        jaw_undercoat=300,
        moustache=2 * (9 * 33 + 184 + 11 * 21),
        jaw_curls=2 * 7 * 29,
        sideburns=200,
        short_beard=1128,
        brows=448,
        upper_lashes=80,
    )
    report = dict(
        library=LIB.name,
        version=bpy.app.version_string,
        nodes=NODES,
        atlas=[2048, 2048],
        guides=dict(scalp=len(g), beard=len(beard_g), brows=len(brow_g)),
        cards=counts,
    )
    (BASE / "work/groom_metrics.json").write_text(json.dumps(report, indent=2))
    print(report, flush=True)
