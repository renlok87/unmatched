"""Prepare the selected CC0 models with board-scale pivots for Blender and Unreal."""

from hashlib import sha256
import json
from math import cos, radians, sin, tau
from pathlib import Path
from random import Random
import struct
import sys

import bpy
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "env_kit")]
import k_blender as kit
from fetch_mapkit_library import CATALOG, LIBRARY
from mapkit_library_data import VARIANTS, asset_name

EXPORT = LIBRARY / "export"
REPORT = EXPORT / "report.json"


def texture_info(doc, slot):
    texture = doc["textures"][slot["index"]]
    image = doc["images"][texture["source"]]["uri"]
    transform = slot.get("extensions", {}).get("KHR_texture_transform", {})
    if transform.get("rotation", 0):
        raise ValueError(f"Unexpected UV rotation for {image}")
    return dict(uri=image, uv=transform.get("texCoord", slot.get("texCoord", 0)),
                scale=transform.get("scale", [1, 1]), offset=transform.get("offset", [0, 0]))


def read_model(path):
    raw = path.read_bytes()
    if path.suffix != ".glb":
        return json.loads(raw)
    magic, version, total, json_size, json_kind = struct.unpack_from("<4sIIII", raw)
    offset = 20 + json_size
    bin_size, bin_kind = struct.unpack_from("<II", raw, offset)
    if (magic, version, total, json_kind, bin_kind, offset + 8 + bin_size) != (
        b"glTF", 2, len(raw), 0x4E4F534A, 0x004E4942, len(raw)
    ):
        raise ValueError(f"Invalid GLB at {path}")
    doc = json.loads(raw[20:offset])
    payload = memoryview(raw)[offset + 8:]
    for index, image in enumerate(doc.get("images", [])):
        view = doc["bufferViews"][image["bufferView"]]
        start = view.get("byteOffset", 0)
        extension = {"image/png": "png", "image/jpeg": "jpg"}[image["mimeType"]]
        image["uri"] = f"embedded_{index:02d}.{extension}"
        path.with_name(image["uri"]).write_bytes(payload[start:start + view["byteLength"]])
    return doc


def get_materials(doc, alpha=None):
    result = {}
    for index, scene_mat in enumerate(doc["materials"]):
        pbr = scene_mat.get("pbrMetallicRoughness", {})
        name = scene_mat.get("name") or f"Material_{index}"
        crystal = name == "Chandelier_03_glass"
        masks = scene_mat.get("alphaMode") in {"MASK", "BLEND"} and not crystal
        textures = {}
        for kind, data in (("BC", pbr.get("baseColorTexture")), ("N", scene_mat.get("normalTexture")),
                           ("ORM", pbr.get("metallicRoughnessTexture")), ("E", scene_mat.get("occlusionTexture"))):
            if data:
                textures[kind] = texture_info(doc, data)
        if masks and alpha:
            textures["A"] = {**textures["BC"], "uri": alpha}
        result[name] = dict(
            slot=f"PH_{index:02d}", label=name, textures=textures,
            mask=masks, clip=scene_mat.get("alphaCutoff", 0.46),
            tint=([0.40, 0.49, 0.53, 1] if crystal else pbr.get("baseColorFactor", [1, 1, 1, 1])),
            roughness=(0.21 if crystal else pbr.get("roughnessFactor", 1)),
            metallic=(0.31 if crystal else pbr.get("metallicFactor", 1)),
        )
    return result


def connect_factor(tree, output, target, factor):
    if factor != 1:
        multiply = tree.nodes.new("ShaderNodeMath")
        multiply.operation = "MULTIPLY"
        multiply.inputs[1].default_value = factor
        tree.links.new(output, multiply.inputs[0])
        output = multiply.outputs[0]
    tree.links.new(output, target)


def build_field_material(source, spec, uv_names):
    material = bpy.data.materials.new(spec["slot"])
    material.use_nodes = True
    tree = material.node_tree
    bsdf = tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = spec["tint"]
    for kind, info in spec["textures"].items():
        if kind == "E":
            continue
        tex = tree.nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(str(source / info["uri"]), check_existing=True)
        if kind != "BC":
            tex.image.colorspace_settings.name = "Non-Color"
        uv = tree.nodes.new("ShaderNodeUVMap")
        uv.uv_map = uv_names[info["uv"]]
        output = uv.outputs[0]
        sx, sy = info["scale"]
        ox, oy = info["offset"]
        if (sx, sy, ox, oy) != (1, 1, 0, 0):
            mapping = tree.nodes.new("ShaderNodeMapping")
            mapping.inputs["Scale"].default_value = (sx, sy, 1)
            mapping.inputs["Location"].default_value = (ox, 1 - sy - oy, 0)
            tree.links.new(output, mapping.inputs["Vector"])
            output = mapping.outputs[0]
        tree.links.new(output, tex.inputs["Vector"])
        if kind == "BC":
            output = tex.outputs["Color"]
            if spec["tint"] != [1, 1, 1, 1]:
                tint = tree.nodes.new("ShaderNodeMixRGB")
                tint.blend_type = "MULTIPLY"
                tint.inputs[0].default_value = 1
                tint.inputs[2].default_value = spec["tint"]
                tree.links.new(output, tint.inputs[1])
                output = tint.outputs[0]
            tree.links.new(output, bsdf.inputs["Base Color"])
        if kind == "A" or (kind == "BC" and spec["mask"] and "A" not in spec["textures"]):
            clip = tree.nodes.new("ShaderNodeMath")
            clip.operation = "GREATER_THAN"
            clip.inputs[1].default_value = spec["clip"]
            tree.links.new(tex.outputs["Color" if kind == "A" else "Alpha"], clip.inputs[0])
            tree.links.new(clip.outputs[0], bsdf.inputs["Alpha"])
        elif kind == "N":
            normal = tree.nodes.new("ShaderNodeNormalMap")
            normal.uv_map = uv.uv_map
            tree.links.new(tex.outputs["Color"], normal.inputs["Color"])
            tree.links.new(normal.outputs["Normal"], bsdf.inputs["Normal"])
        elif kind == "ORM":
            channels = tree.nodes.new("ShaderNodeSeparateColor")
            tree.links.new(tex.outputs["Color"], channels.inputs[0])
            connect_factor(tree, channels.outputs["Green"], bsdf.inputs["Roughness"], spec["roughness"])
            connect_factor(tree, channels.outputs["Blue"], bsdf.inputs["Metallic"], spec["metallic"])
    return material


def load_source(slug, source, gltf, nodes):
    if slug == "tree_small_02":
        blend, = source.glob("*.blend")
        with bpy.data.libraries.load(str(blend)) as (_, scene):
            scene.objects = list(nodes)
        for obj in scene.objects:
            bpy.context.collection.objects.link(obj)
        return scene.objects
    bpy.ops.import_scene.gltf(filepath=str(gltf))
    return [obj for obj in bpy.context.scene.objects if obj.type == "MESH" and (not nodes or obj.name in nodes)]


def arrange_gate(obj):
    if obj.name.endswith(("left_door", "right_door")):
        lo, hi = kit.S.world_bounds([obj])
        left = obj.name.endswith("left_door")
        at = Vector((lo.x if left else hi.x, (lo.y + hi.y) / 2, 0))
        hinge = Matrix.Translation(at) @ Matrix.Rotation(radians(43 if left else -43), 4, "Z")
        obj.matrix_world = hinge @ Matrix.Translation(-at) @ obj.matrix_world


def dress_bookshelf(obj, materials):
    palette = {
        "Oxblood": (0.21, 0.053, 0.035, 1), "Forest": (0.064, 0.105, 0.068, 1),
        "Slate": (0.061, 0.098, 0.145, 1), "Walnut": (0.20, 0.123, 0.064, 1),
        "Paper": (0.47, 0.36, 0.21, 1), "Gilt": (0.40, 0.24, 0.085, 1),
    }
    for label, tint in palette.items():
        slot = f"PH_Book_{label}"
        spec = dict(slot=slot, label=f"LibraryBook_{label}", textures={}, mask=False, clip=0.5,
                    tint=list(tint), roughness=0.72, metallic=0.24 if label == "Gilt" else 0)
        mat = bpy.data.materials.new(slot)
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        bsdf.inputs["Base Color"].default_value = tint
        bsdf.inputs["Roughness"].default_value = spec["roughness"]
        bsdf.inputs["Metallic"].default_value = spec["metallic"]
        materials[slot] = (mat, spec)

    vertices, faces, labels = [], [], []

    def box(label, x0, x1, y0, y1, z0, z1):
        i = len(vertices)
        vertices.extend((x / 100, y / 100, z / 100) for z in (z0, z1)
                        for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)))
        quads = ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7))
        faces.extend(tuple(i + j for j in face) for face in quads)
        labels.extend([label] * len(quads))

    rng = Random(171)
    bindings = ("Oxblood", "Forest", "Slate", "Walnut")
    for row, (base, ceiling) in enumerate(((7.02, 24), (27.02, 43), (46.02, 63),
                                           (66.02, 84), (87.02, 111), (114.02, 138))):
        x = rng.uniform(-41, -33)
        for count in range(rng.randrange(12, 17)):
            width = rng.uniform(2.8, 5.1)
            height = rng.uniform((ceiling - base) * 0.56, ceiling - base)
            y = rng.uniform(-17, -13)
            depth = rng.uniform(9, 17)
            binding = rng.choice(bindings)
            box("Paper", x + 0.27, x + width - 0.27, y + 0.42, y + depth - 0.3, base + 0.3, base + height - 0.22)
            for side in (x, x + width - 0.32):
                box(binding, side, side + 0.32, y, y + depth, base, base + height)
            box(binding, x, x + width, y - 0.42, y + 0.46, base, base + height)
            if (row + count) % 3 != 1:
                for band in (0.13, 0.72, 0.79):
                    z = base + height * band
                    box("Gilt", x + 0.3, x + width - 0.3, y - 0.49, y - 0.42, z, z + 0.20)
            x += width + (rng.uniform(3, 8) if count in (3, 8) else rng.uniform(0.25, 0.65))
            if x > 35:
                break

    books = bpy.data.meshes.new("Books and gilt bindings")
    books.from_pydata(vertices, [], faces)
    shelf_dress = bpy.data.objects.new("Shelved books", books)
    bpy.context.collection.objects.link(shelf_dress)
    used = list(dict.fromkeys(labels))
    for label in used:
        books.materials.append(materials[f"PH_Book_{label}"][0])
    indices = {label: index for index, label in enumerate(used)}
    books.polygons.foreach_set("material_index", [indices[label] for label in labels])
    shelf_dress.select_set(True)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.join()


def fill_fountain(obj, materials):
    slot = "PH_Fountain_Water"
    water = bpy.data.materials.new(slot)
    water.diffuse_color = (0.019, 0.067, 0.077, 1.0)
    materials[slot] = (water, {"slot": slot, "label": "MapKit_FountainWater"})
    vertices, faces = [], []
    segments = 96
    # The two levels meet the inner rims after the board-scale transform.
    for radius, elevation in ((1.04, 0.872), (0.42, 1.333)):
        centre = len(vertices)
        vertices.append((0, 0, elevation))
        for segment in range(segments):
            angle = tau * segment / segments
            vertices.append((radius * cos(angle), radius * sin(angle), elevation))
        faces.extend((centre, centre + 1 + i, centre + 1 + (i + 1) % segments)
                     for i in range(segments))
    mesh = bpy.data.meshes.new("Water in the two bowls")
    mesh.from_pydata(vertices, [], faces)
    mesh.materials.append(water)
    basins = bpy.data.objects.new("Fountain water", mesh)
    bpy.context.collection.objects.link(basins)
    basins.select_set(True)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.join()


def prepare(variant, record):
    slug, nodes, dimension = VARIANTS[variant]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    source = LIBRARY / "source" / slug
    gltf = source / record["gltf"]
    specs = get_materials(read_model(gltf), record.get("alpha"))
    if slug == "stone_garden_fountain":
        specs["Material_0"]["tint"] = [0.72, 0.62, 0.47, 1]
    objects = load_source(slug, source, gltf, nodes)
    if slug == "large_iron_gate":
        objects = [obj for obj in objects if not obj.name.endswith("bolt")]
        for obj in objects:
            arrange_gate(obj)
    if not objects:
        raise ValueError(f"No mesh for {variant}")
    budget = {"tree_small_02": 0.19, "pine_roots": 0.49, "root_cluster_02": 0.62}
    if slug in budget:
        for obj in objects:
            bpy.context.view_layer.objects.active = obj
            decimate = obj.modifiers.new("Board camera mesh budget", "DECIMATE")
            decimate.ratio = budget[slug]
            bpy.ops.object.modifier_apply(modifier=decimate.name)

    materials = {}
    transforms = [obj.matrix_world.copy() for obj in objects]
    bpy.ops.object.select_all(action="DESELECT")
    for obj, transform in zip(objects, transforms):
        obj.parent = None
        obj.data = obj.data.copy()
        obj.data.transform(transform)
        obj.matrix_world = Matrix.Identity(4)
        for index, orig in enumerate(obj.data.materials):
            spec = specs[orig.name]
            slot = spec["slot"]
            if slot not in materials:
                materials[slot] = (build_field_material(source, spec, [uv.name for uv in obj.data.uv_layers]), spec)
            obj.data.materials[index] = materials[slot][0]
        obj.select_set(True)
    obj = objects[0]
    bpy.context.view_layer.objects.active = obj
    if len(objects) > 1:
        bpy.ops.object.join()
    lo, hi = kit.S.world_bounds([obj])
    pivot = Vector(((hi.x + lo.x) / 2, (hi.y + lo.y) / 2, lo.z))
    scale = dimension / (max(hi - lo) * 100)
    obj.data.transform(Matrix.Scale(scale, 4) @ Matrix.Translation(-pivot))
    if slug == "wooden_bookshelf_worn":
        dress_bookshelf(obj, materials)
    height_scale = {"large_iron_gate": 0.54, "rock_face_02": 0.44, "moss_01": 0.26, "stone_garden_fountain": 0.49}.get(slug, 1)
    if height_scale != 1:
        obj.data.transform(Matrix.Diagonal((1, 1, height_scale, 1)))
    if slug == "stone_garden_fountain":
        fill_fountain(obj, materials)
    obj.name = asset_name(variant)
    obj.data.name = obj.name
    bpy.ops.outliner.orphans_purge(do_local_ids=True, do_linked_ids=False, do_recursive=True)
    fbx = EXPORT / f"{obj.name}.fbx"
    kit.export(obj, fbx)
    bpy.ops.file.pack_all()
    bpy.data.libraries.write(str(EXPORT / f"{obj.name}.blend"), {obj.data}, compress=True)
    low, high = kit.S.world_bounds([obj])
    result = dict(slug=slug, mesh=obj.name, sha256=sha256(fbx.read_bytes()).hexdigest(),
                  size=[round(component * 100, 2) for component in high - low],
                  triangles=kit.S.triangles(obj), materials=[materials[m.name][1] for m in obj.data.materials])
    print(f"{variant}: {result['triangles']} triangles, bounds {result['size']}", flush=True)
    return result


def run():
    EXPORT.mkdir(parents=True, exist_ok=True)
    records = json.loads(CATALOG.read_text(encoding="utf8"))["assets"]
    selected = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else list(VARIANTS)
    report = json.loads(REPORT.read_text(encoding="utf8")) if REPORT.exists() else {}
    for variant in selected:
        slug = VARIANTS[variant][0]
        report[variant] = prepare(variant, records[slug])
    REPORT.write_text(json.dumps(report, indent=2), encoding="utf8")


if __name__ == "__main__":
    run()
