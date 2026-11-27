"""Import verified board-scale CC0 meshes into the worktree's Unreal project."""

from hashlib import sha256
import json
from pathlib import Path
import re
import sys

import unreal as u

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "env_kit")]
from fetch_mapkit_library import LIBRARY, ROOT
from mapkit_library_data import asset_package
from ue_import_mapkit_scenes import EAL, MEL, SCENE_CLOCK, custom_output, env, expression, fountain_water, save_animated

EXPORT = LIBRARY / "export"
TAG = "MapKitSceneSource"
PROPERTY = u.MaterialProperty


def publish_texture(folder, slug, kind, info):
    source = LIBRARY / "source" / slug / info["uri"]
    texture_path = f"{folder}/T_{source.stem}_{kind}"
    env.import_texture(dict(abs=str(source), path=str(source.relative_to(ROOT)),
                            sha256=sha256(source.read_bytes()).hexdigest()), texture_path,
                       "E" if kind == "A" else kind, "opengl", False)
    return u.load_asset(texture_path)


def sample(mat, texture, kind, info, y):
    samplers = u.MaterialSamplerType
    sampler = {"BC": samplers.SAMPLERTYPE_COLOR, "N": samplers.SAMPLERTYPE_NORMAL}.get(
        kind, samplers.SAMPLERTYPE_MASKS)
    node = expression(mat, u.MaterialExpressionTextureSample, -450, y, texture=texture, sampler_type=sampler)
    sx, sy = info["scale"]
    ox, oy = info["offset"]
    if info["uv"] or (sx, sy, ox, oy) != (1, 1, 0, 0):
        uv = expression(mat, u.MaterialExpressionTextureCoordinate, -850, y, coordinate_index=info["uv"],
                        u_tiling=sx, v_tiling=sy)
        if ox or oy:
            offset = expression(mat, u.MaterialExpressionConstant2Vector, -850, y + 60, r=ox, g=oy)
            add = expression(mat, u.MaterialExpressionAdd, -620, y)
            MEL.connect_material_expressions(uv, "", add, "A")
            MEL.connect_material_expressions(offset, "", add, "B")
            uv = add
        MEL.connect_material_expressions(uv, "", node, "Coordinates")
    return node


def scalar_channel(mat, samples, kind, channel, factor, target, y):
    node = samples.get(kind)
    if node is None or factor == 0:
        node = expression(mat, u.MaterialExpressionConstant, -160, y, r=factor)
        channel = ""
    elif factor != 1:
        multiplied = expression(mat, u.MaterialExpressionMultiply, -160, y, const_b=factor)
        MEL.connect_material_expressions(node, channel, multiplied, "A")
        node, channel = multiplied, ""
    MEL.connect_material_property(node, channel, target)


def material(folder, slug, spec):
    if spec["slot"] == "PH_Fountain_Water":
        return fountain_water()
    name = "M_" + re.sub(r"[^A-Za-z0-9_]+", "_", spec["label"])
    path = f"{folder}/{name}"
    revision = sha256(Path(__file__).read_bytes() + json.dumps(spec).encode()).hexdigest()
    textures = {kind: publish_texture(folder, slug, kind, info) for kind, info in spec["textures"].items()}
    mat = u.load_asset(path) if EAL.does_asset_exist(path) else None
    if mat is not None and EAL.get_metadata_tag(mat, TAG) == revision:
        return mat
    if mat is None:
        mat = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.Material, u.MaterialFactoryNew())
    MEL.delete_all_material_expressions(mat)
    if spec["mask"]:
        mat.set_editor_property("blend_mode", u.BlendMode.BLEND_MASKED)
        mat.set_editor_property("two_sided", True)
        mat.set_editor_property("opacity_mask_clip_value", spec["clip"])
        mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    samples = {kind: sample(mat, texture, kind, spec["textures"][kind], i * 240)
               for i, (kind, texture) in enumerate(textures.items())}
    bc = samples.get("BC")
    color, output = bc, "RGB"
    if bc is None or spec["tint"] != [1, 1, 1, 1]:
        tint = expression(mat, u.MaterialExpressionConstant3Vector, -510, -155,
                          constant=u.LinearColor(*spec["tint"]))
        color = tint
        if bc is not None:
            color = expression(mat, u.MaterialExpressionMultiply, -245, -125)
            MEL.connect_material_expressions(bc, "RGB", color, "A")
            MEL.connect_material_expressions(tint, "", color, "B")
        output = ""
    MEL.connect_material_property(color, output, PROPERTY.MP_BASE_COLOR)
    if "N" in samples:
        MEL.connect_material_property(samples["N"], "RGB", PROPERTY.MP_NORMAL)
    if "E" in samples:
        MEL.connect_material_property(samples["E"], "R", PROPERTY.MP_AMBIENT_OCCLUSION)
    scalar_channel(mat, samples, "ORM", "G", spec["roughness"], PROPERTY.MP_ROUGHNESS, 460)
    scalar_channel(mat, samples, "ORM", "B", spec["metallic"], PROPERTY.MP_METALLIC, 570)
    if spec["mask"]:
        MEL.connect_material_property(samples.get("A", bc), "R" if "A" in samples else "A", PROPERTY.MP_OPACITY_MASK)
        scatter = expression(mat, u.MaterialExpressionMultiply, -170, 150, const_b=0.48)
        MEL.connect_material_expressions(color, output, scatter, "A")
        MEL.connect_material_property(scatter, "", PROPERTY.MP_SUBSURFACE_COLOR)
    if spec["label"] in {"tree_small_02_leaves", "tree_small_02_branches"}:
        clock = {"Live": expression(mat, u.MaterialExpressionCollectionParameter, -650, 970,
                                    collection=u.load_asset(SCENE_CLOCK), parameter_name="Live"),
                 "Seconds": expression(mat, u.MaterialExpressionTime, -650, 1060),
                 "Pos": expression(mat, u.MaterialExpressionWorldPosition, -650, 1150)}
        custom_output(mat, "Canopy breeze", """
            float phase = dot(Pos.xy, float2(0.014, 0.008));
            float wave = sin(Seconds * 1.65 + phase) + 0.33 * sin(Seconds * 2.54 - phase);
            return Live * wave * float3(1.35, 0.6, 0.16);
        """, PROPERTY.MP_WORLD_POSITION_OFFSET, clock)
    save_animated(mat, revision)
    return mat


def import_model(variant, row, materials):
    path = asset_package(variant)
    source = EXPORT / f"{row['mesh']}.fbx"
    digest = sha256(source.read_bytes()).hexdigest()
    if digest != row["sha256"]:
        raise RuntimeError(f"Stale build report for {variant}")
    mesh = u.load_asset(path) if EAL.does_asset_exist(path) else None
    if mesh is None or EAL.get_metadata_tag(mesh, TAG) != digest:
        env.import_mesh(dict(abs=str(source), path=str(source.relative_to(ROOT))), path, 1)
        mesh = u.load_asset(path)
    if not isinstance(mesh, u.StaticMesh):
        raise RuntimeError(f"Could not load {path}")
    actual = {}
    for i, slot in enumerate(mesh.get_editor_property("static_materials")):
        name = str(slot.get_editor_property("imported_material_slot_name"))
        shader = materials[name]
        if not shader:
            raise RuntimeError(f"Missing {name} for {path}")
        mesh.set_material(i, shader)
        actual[name] = shader.get_path_name()
    if actual.keys() != materials.keys():
        raise RuntimeError(f"Unexpected materials at {path}: {actual}")
    bounds = mesh.get_bounding_box()
    extent = bounds.max - bounds.min
    # UM_FBX_v1 turns the Blender front (-Y) into Unreal +X.
    width, depth, height = row["size"]
    expected = [depth, width, height]
    # The static mesh builder drops degenerate triangles at the edges of leaf cards.
    if any(abs(a - b) > max(0.25, b * 0.01) for a, b in zip((extent.x, extent.y, extent.z), expected)) or abs(bounds.min.z) > 0.1:
        raise RuntimeError(f"Incorrect pivot or bounds at {path}: {bounds}, expected size {expected}")
    EAL.set_metadata_tag(mesh, TAG, digest)
    if not EAL.save_loaded_asset(mesh, False):
        raise RuntimeError(f"Could not save {path}")
    return dict(path=path, size=expected, triangles=row["triangles"], materials=actual, sha256=digest)


def run(variants=None):
    if Path(u.Paths.project_dir()).resolve() != ROOT / "unreal/Unmatched":
        raise RuntimeError("Open the worktree project before importing the map library")
    rows = json.loads((EXPORT / "report.json").read_text(encoding="utf8"))
    cache, imported = {}, {}
    for variant in variants if variants is not None else rows:
        row = rows[variant]
        folder, _ = asset_package(variant).rsplit("/", 1)
        slug = row["slug"]
        materials = {}
        for spec in row["materials"]:
            key = (slug, spec["slot"])
            if key not in cache:
                cache[key] = material(folder, slug, spec)
            materials[spec["slot"]] = cache[key]
        imported[variant] = import_model(variant, row, materials)
        u.log(f"MAPKIT-LIBRARY {variant}: {imported[variant]}")
    (EXPORT / "unreal-import.json").write_text(json.dumps(imported, indent=2), encoding="utf8")
