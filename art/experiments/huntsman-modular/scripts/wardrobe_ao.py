"""Bake short-range contact shading across the outfit without sharing UV islands or materials.

UV0 carries the scanned surfaces, UV1 the strand parameters, UV2 the baked accessibility.
Volumes are sampled in the fitted rest pose so the result follows the garment through each take.
"""

from pathlib import Path
import hashlib
import json

import bpy
import numpy as np

from blender_runtime import GpuBakeSlot
from coat_cloth import setup_cycles_gpu

WORK = Path(__file__).resolve().parents[1] / "work"
RADIUS = 0.063
SAMPLES = 18


def geometry(parts, keys):
    verts, faces, indices = [], [], {}
    start = 0
    for key in keys:
        data = parts[key].data
        co = np.zeros((len(data.vertices), 3), np.float32)
        data.vertices.foreach_get("co", co.ravel())
        if key == "Axe":
            # Socket space is centred in the hand, separate from the garments.
            co[:, 0] += 2.4
        offset = len(verts)
        verts.extend(co.tolist())
        opaque = {i for i, m in enumerate(data.materials) if m.name.split(".")[0] != "MAT_Huntsman_Fur"}
        corners = []
        for face in data.polygons:
            if face.material_index in opaque:
                faces.append(tuple(offset + i for i in face.vertices))
                corners.extend(face.loop_indices)
        end = start + len(corners)
        indices[key] = (start, end, np.asarray(corners, np.int32))
        start = end
    bake = bpy.data.meshes.new("_HuntsmanOcclusion")
    bake.from_pydata(verts, [], faces)
    bake.update()
    assert len(bake.loops) == start
    return bake, indices


def ambient_shader():
    mat = bpy.data.materials.new("_HuntsmanAmbient")
    mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    ao = tree.nodes.new("ShaderNodeAmbientOcclusion")
    ao.inputs["Distance"].default_value = RADIUS
    ao.samples = SAMPLES
    emit = tree.nodes.new("ShaderNodeEmission")
    output = tree.nodes.new("ShaderNodeOutputMaterial")
    tree.links.new(ao.outputs["AO"], emit.inputs["Color"])
    tree.links.new(emit.outputs[0], output.inputs["Surface"])
    return mat


def bake_geometry(scene, geo, tag):
    ob = bpy.data.objects.new(geo.name, geo)
    scene.collection.objects.link(ob)
    mat = ambient_shader()
    geo.materials.append(mat)
    attr = geo.color_attributes.new(name="Accessibility", type="FLOAT_COLOR", domain="CORNER")
    geo.color_attributes.active_color = attr
    geo.color_attributes.render_color_index = 0
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    scene.render.bake.use_selected_to_active = False
    scene.render.bake.use_clear = True
    scene.cycles.samples = 1
    scene.cycles.use_denoising = False
    setup_cycles_gpu(scene)
    with GpuBakeSlot(worker_name="huntsman-contact-" + tag, max_slots=2):
        status = bpy.ops.object.bake(type="EMIT", target="VERTEX_COLORS", use_selected_to_active=False)
        if "FINISHED" not in status:
            raise RuntimeError("Garment AO bake failed")
    result = np.empty((len(geo.loops), 4), np.float32)
    attr.data.foreach_get("color", result.ravel())
    bpy.data.objects.remove(ob, do_unlink=True)
    bpy.data.materials.remove(mat)
    values = result[:, 0].copy()
    if not (np.isfinite(values).all() and np.ptp(values) > 0.2 and values.max() > 0.7):
        raise RuntimeError(f"Unusable vertex bake {tag}, span {values.min()}..{values.max()}")
    return np.clip(values, 0.0, 1.0)


def bake_contacts(scene, parts):
    visible = {o: o.hide_render for o in scene.objects}
    for o in visible:
        o.hide_render = True
    # Contact occluders that change between skins are isolated from the other cut.
    groups = [
        ("coat", ("Gear", "Cap", "Coat", "Collar", "Boots", "Trousers", "Bracers", "Axe"), ()),
        ("wolf", ("WolfMantle",), ("Coat", "Gear")),
        ("vest", ("ShirtVest",), ("Gear", "Trousers", "Bracers")),
    ]
    report = dict(engine="CYCLES", device="OPTIX", samples=SAMPLES, radius_m=RADIUS, channel=2, parts={}, cache=[])
    try:
        for tag, targets, extra in groups:
            geo, idx = geometry(parts, targets + extra)
            count = len(geo.loops)
            co = np.empty(3 * len(geo.vertices), np.float32)
            geo.vertices.foreach_get("co", co)
            loops = np.empty(count, np.int32)
            geo.loops.foreach_get("vertex_index", loops)
            digest = hashlib.sha256(f"surface-v1-{SAMPLES}-{RADIUS}".encode())
            digest.update(np.round(co, 5).tobytes())
            digest.update(loops.tobytes())
            cache = WORK / f"huntsman_bake_{tag}_v{digest.hexdigest()[:10]}.npz"
            if cache.exists():
                with np.load(cache, allow_pickle=False) as file:
                    values = file["occlusion"]
            else:
                values = bake_geometry(scene, geo, tag)
                np.savez_compressed(cache, occlusion=values)
            if values.shape != (count,):
                raise ValueError(cache)
            report["cache"].append(cache.name)
            bpy.data.meshes.remove(geo)
            for key in targets:
                start, stop, corners = idx[key]
                data = parts[key].data
                if len(data.uv_layers) != 2:
                    raise ValueError((key, list(data.uv_layers)))
                uv = data.uv_layers.new(name="UVContact", do_init=False)
                packed = np.ones((len(data.loops), 2), np.float32)
                packed[corners, 0] = values[start:stop]
                uv.data.foreach_set("uv", packed.ravel())
                data.uv_layers.active_index = 0
                data.uv_layers[0].active_render = True
                report["parts"][key] = dict(corners=stop - start, mean=round(float(values[start:stop].mean()), 4))
                print("Huntsman AO", key, report["parts"][key], flush=True)
    finally:
        for o, state in visible.items():
            o.hide_render = state
    (WORK / "wardrobe_ao.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
