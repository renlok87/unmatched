"""Blender utilities local to the Bruce Lee rebuild. All working coordinates are metres."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from ensemble import SPEC as SPEC

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "tools/art/modular-swarm"))
from core.env_bootstrap import bootstrap
from core.gpu_lock import GpuBakeSlot

# Blender uses isolated mode. Make the local, matching CPython site packages available.
bootstrap()

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parents[2]
CONTRACT = ROOT / "contract"
MH = CONTRACT / "metahuman_export"
WORK = ROOT / "work"
TEX = ROOT / "textures"
SCRATCH = ROOT / "scratch"
for path in (TEX, WORK, SCRATCH, ROOT / "export/fbx"):
    path.mkdir(parents=True, exist_ok=True)

LOOK = json.loads((CONTRACT / "lookdev_bible.json").read_text(encoding="utf8"))
UP = Vector((0, 0, 1))
FRONT = Vector((0, -1, 0))
X = Vector((1, 0, 0))
SIDES = (("l", 1), ("r", -1))


def write_json(path, obj):
    path.write_text(json.dumps(obj, indent=2, allow_nan=False, ensure_ascii=False) + "\n", encoding="utf8")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check(condition, msg):
    if not condition:
        raise RuntimeError(msg)


def rgb(key):
    return np.array(bytes_to_rgb(LOOK["palette"].get(key, key)), dtype=np.float32) / 255


def bytes_to_rgb(color):
    return list(bytes.fromhex(color.lstrip("#")))


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def ease(a, b, x):
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def v3(p):
    return [round(float(c), 7) for c in p]


def active(obj, *others):
    bpy.ops.object.select_all(action="DESELECT")
    for o in (obj, *others):
        o.select_set(True)
    bpy.context.view_layer.objects.active = obj


def apply(obj, modifier):
    active(obj)
    bpy.ops.object.modifier_apply(modifier=modifier.name)


def join(obj, *others):
    active(obj, *others)
    bpy.ops.object.join()
    return obj


def mesh(name, points, polygons, mats, indices=None, uv=None):
    data = bpy.data.meshes.new(name)
    data.from_pydata(points, [], polygons)
    data.update()
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    for mat in mats:
        data.materials.append(material(mat) if isinstance(mat, str) else mat)
    if indices is not None:
        data.polygons.foreach_set("material_index", np.array(indices, dtype=np.int32))
    data.polygons.foreach_set("use_smooth", np.ones(len(polygons), dtype=bool))
    if uv is not None:
        layer = data.uv_layers.new(name="UVMap")
        layer.data.foreach_set("uv", np.asarray(uv, dtype=np.float32).ravel())
    data.update()
    return obj


def select_faces(obj, predicate, name):
    result = obj.copy()
    result.data = obj.data.copy()
    result.name = result.data.name = name
    bpy.context.scene.collection.objects.link(result)
    result.modifiers.clear()
    result.parent = None
    result.matrix_world = Matrix.Identity(4)
    result.data.transform(obj.matrix_world)
    bm = bmesh.new()
    bm.from_mesh(result.data)
    discard = [f for f in bm.faces if not predicate(f)]
    bmesh.ops.delete(bm, geom=discard, context="FACES")
    bm.normal_update()
    bm.to_mesh(result.data)
    bm.free()
    result.data.update()
    check(len(result.data.polygons), "Empty surface: " + name)
    return result


def weights(obj):
    names = [g.name for g in obj.vertex_groups]
    return [{names[g.group]: g.weight for g in v.groups if g.weight > 1e-7} for v in obj.data.vertices]


def bind(obj, arm, rows=None):
    obj.modifiers.clear()
    if rows is not None:
        obj.vertex_groups.clear()
        if isinstance(rows, str):
            obj.vertex_groups.new(name=rows).add(list(range(len(obj.data.vertices))), 1, "REPLACE")
        else:
            check(len(rows) == len(obj.data.vertices), "Wrong weight count: " + obj.name)
            groups = {k: obj.vertex_groups.new(name=k) for k in sorted(set().union(*rows))}
            for i, row in enumerate(rows):
                items = sorted(((k, v) for k, v in row.items() if v > 0.0001), key=lambda p: -p[1])[:8]
                total = sum(v for _, v in items)
                check(total > 0, f"Unbound {obj.name} vertex {i}")
                for key, value in items:
                    groups[key].add([i], float(value / total), "REPLACE")
    check(all(g.name in arm.data.bones for g in obj.vertex_groups), "Unknown bone on " + obj.name)
    obj.parent = arm
    mod = obj.modifiers.new("Linear skinning", "ARMATURE")
    mod.object = arm
    mod.use_deform_preserve_volume = False
    return obj


def coords(obj, evaluated=False, attr="co"):
    if evaluated:
        obj = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    a = np.empty(len(obj.data.vertices) * 3, dtype=np.float32)
    obj.data.vertices.foreach_get(attr, a)
    return a.reshape((-1, 3))


def set_coords(obj, a):
    obj.data.vertices.foreach_set("co", np.ascontiguousarray(a, dtype=np.float32).ravel())
    obj.data.update()


def uv2(obj, repeat=8):
    data = obj.data
    layer = data.uv_layers[0]
    layer.name = "UVMap"
    uv = np.empty(len(data.loops) * 2, dtype=np.float32)
    layer.data.foreach_get("uv", uv)
    t = data.uv_layers.get("UVTile") or data.uv_layers.new(name="UVTile")
    t.data.foreach_set("uv", uv * repeat)
    data.uv_layers.active_index = 0
    layer.active_render = True


def gpu():
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "GPU"
    scene.cycles.use_denoising = False
    addon = bpy.context.preferences.addons["cycles"].preferences
    addon.compute_device_type = "OPTIX"
    addon.refresh_devices()
    for dev in addon.devices:
        dev.use = dev.type == "OPTIX"
    names = [dev.name for dev in addon.devices if dev.use]
    check(names, "An OptiX device is required")
    print("OptiX", names, flush=True)
    return scene


def save_png(label, data):
    from PIL import Image

    path = TEX / ("T_BruceLee_" + label + ".png")
    check(np.isfinite(data).all(), "Invalid " + label)
    Image.fromarray(np.clip(data * 255 + 0.5, 0, 255).astype(np.uint8)).save(path, compress_level=3)
    return path


def material(name):
    key = "BL_" + name
    return bpy.data.materials.get(key) or bpy.data.materials.new(key)


def preview_material(name, tex=None, color=None, masked=False, roughness=0.65):
    mat = material(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    bs = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bs.inputs["Roughness"].default_value = roughness
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(bs.outputs[0], out.inputs[0])
    if tex:
        img = nt.nodes.new("ShaderNodeTexImage")
        img.image = bpy.data.images.load(str(TEX / f"T_BruceLee_{tex}_BC.png"), check_existing=True)
        nt.links.new(img.outputs["Color"], bs.inputs["Base Color"])
        if masked:
            nt.links.new(img.outputs["Alpha"], bs.inputs["Alpha"])
    elif color:
        bs.inputs["Base Color"].default_value = (*np.power(rgb(color), 2.2), 1.0)
    return mat


def extend(arr, valid):
    from scipy.ndimage import distance_transform_edt

    indices = distance_transform_edt(~valid, return_distances=False, return_indices=True)
    return arr[tuple(indices)]


def bake(lp, hp, slot, tag, size=2048, cage=0.008, samples=24, world_maps=True):
    """Keep the entire connected low mesh. Other UV islands render to a dedicated 16px target."""
    from PIL import Image

    scene = gpu()
    signature = hashlib.sha256(f"{tag}_{slot}_{size}_{cage}_{samples}_{world_maps}_3".encode())
    for o in (lp, hp):
        signature.update(coords(o).tobytes())
        signature.update(coords(o, attr="normal").tobytes())
        uv = np.empty(len(o.data.loops) * 2, dtype=np.float32)
        o.data.uv_layers[0].data.foreach_get("uv", uv)
        signature.update(uv.tobytes())
        slots = np.empty(len(o.data.polygons), dtype=np.int32)
        o.data.polygons.foreach_get("material_index", slots)
        signature.update(slots.tobytes())
    cache = WORK / f"bruce_bake_{tag}_{size}_v{int(signature.hexdigest()[:10], 16)}_mh.npz"
    if cache.exists():
        print("Matched bake", cache.name, flush=True)
        with np.load(cache) as data:
            return dict(data), cache.name
    mats = list(lp.data.materials)
    state = [(o, o.hide_render) for o in scene.objects]
    for obj, _ in state:
        obj.hide_render = obj not in (lp, hp)
    if scene.world is None:
        scene.world = bpy.data.worlds.new("BruceBake")
    scene.world.light_settings.distance = 0.065
    scene.render.bake.use_clear = True
    lp.data.uv_layers.active_index = 0

    def target(n, channel):
        image = bpy.data.images.new("BruceBake", n, n, alpha=True, float_buffer=True)
        image.colorspace_settings.name = "Non-Color"
        mat = bpy.data.materials.new("BruceBake")
        mat.use_nodes = True
        tree = mat.node_tree
        tree.nodes.clear()
        out = tree.nodes.new("ShaderNodeOutputMaterial")
        if channel in ("NORMAL", "AO"):
            surf = tree.nodes.new("ShaderNodeBsdfDiffuse")
        else:
            surf = tree.nodes.new("ShaderNodeEmission")
            if channel == "MASK":
                surf.inputs["Color"].default_value = (1, 1, 1, 1)
            else:
                geo = tree.nodes.new("ShaderNodeNewGeometry")
                tree.links.new(geo.outputs[channel], surf.inputs["Color"])
        tree.links.new(surf.outputs[0], out.inputs[0])
        img = tree.nodes.new("ShaderNodeTexImage")
        img.image = image
        tree.nodes.active = img
        return mat, image

    def render(channel):
        print("Bake", tag, channel, flush=True)
        project = channel in ("NORMAL", "AO")
        mat, img = target(size, channel)
        dummy, tiny = target(16, channel)
        try:
            for i in range(len(mats)):
                lp.data.materials[i] = mat if i == slot else dummy
            scene.cycles.samples = samples if channel == "AO" else 1
            active(lp, *([hp] if project else []))
            flag = bpy.ops.object.bake(
                type=channel if project else "EMIT",
                use_clear=True,
                margin=0,
                use_selected_to_active=project,
                cage_extrusion=cage,
                max_ray_distance=cage * 2.5,
                normal_space="TANGENT",
                normal_g="NEG_Y",
            )
            check("FINISHED" in flag, "Failed: " + channel)
            buf = np.empty(size * size * 4, dtype=np.float32)
            img.pixels.foreach_get(buf)
            return buf.reshape(size, size, 4)[::-1].copy()
        finally:
            for i, old in enumerate(mats):
                lp.data.materials[i] = old
            for m, im in [(mat, img), (dummy, tiny)]:
                bpy.data.materials.remove(m)
                bpy.data.images.remove(im)

    try:
        with GpuBakeSlot(worker_name="BruceLee-" + tag, max_slots=2):
            valid = render("MASK")[..., 0] > 0.5
            check(valid.mean() > 0.005 and valid.mean() < 0.99, f"UV coverage {valid.mean()}")
            result = {"mask": valid}
            if world_maps:
                result["pos"] = render("Position")[..., :3]
                print("Position range", result["pos"][valid].min(0), result["pos"][valid].max(0), flush=True)
                result["nrm"] = render("Normal")[..., :3]
            dx = render("NORMAL")[..., :3]
            ao = render("AO")[..., 0]
            good = valid & (dx[..., 2] > 0.55) & (ao > 0.006)
            print(
                "Bake coverage, normals, AO",
                tag,
                valid.mean(),
                (dx[..., 2][valid] > 0.55).mean(),
                (ao[valid] > 0.006).mean(),
                flush=True,
            )
            if good.sum() <= valid.sum() * 0.88:
                Image.fromarray((good * 255).astype(np.uint8)).save(SCRATCH / f"{tag}_rays.png")
            check(good.sum() > valid.sum() * 0.88, f"Excessive bake misses for {tag}")
            result["normal_dx"] = extend(dx, good)
            result["ao"] = extend(ao, good)
            print("Coverage / hits", tag, float(valid.mean()), float(good.sum() / valid.sum()), flush=True)
    finally:
        for o, prev in state:
            o.hide_render = prev
    np.savez_compressed(cache, **result)
    return result, cache.name
