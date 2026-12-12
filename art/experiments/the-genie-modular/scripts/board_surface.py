"""Retain skinning, material sections and MikkTSpace at board scale."""

from collections import defaultdict
import bpy
import numpy as np
from board_reduce import Source, vectorized
from board_inlay import embroidery
from board_budget import RIBBONS, SOLIDS


def surface_coordinates(uv):
    """Give collapsed source UV edges a tangent frame without moving vertices or baked AO.

    Keep the longest edge and open its opposite corner by roughly one half-precision
    ULP or two 2K texels. UV1 (strand parameters) and UV2 (baked contact) are data.
    """
    faces = uv.copy().reshape(-1, 3, 2)
    a, b = faces[:, 1] - faces[:, 0], faces[:, 2] - faces[:, 0]
    flat = np.flatnonzero(np.abs(a[:, 0] * b[:, 1] - b[:, 0] * a[:, 1]) <= 1e-12)
    for idx in flat:
        tri = faces[idx]
        edges = np.roll(tri, -1, axis=0) - tri
        lengths = np.linalg.norm(edges, axis=1)
        edge = int(lengths.argmax())
        if lengths[edge] < 1e-6:
            tri[1, 0] += 1 / 2048
            tri[2, 1] += 1 / 2048
            continue
        direction = edges[edge] / lengths[edge]
        normal = np.array((-direction[1], direction[0]))
        corner = tri[(edge + 2) % 3]
        if np.dot(normal, 0.5 - (corner % 1)) < 0:
            normal *= -1
        corner += normal * max(1.0, np.abs(corner).max()) / 1024
    return faces.reshape(-1, 2)


def bad_surface_corners(mesh):
    mesh.calc_tangents(uvmap=mesh.uv_layers[0].name)
    normals = np.empty(len(mesh.loops) * 3, dtype=np.float32)
    tangent = np.empty_like(normals)
    mesh.loops.foreach_get("normal", normals)
    mesh.loops.foreach_get("tangent", tangent)
    mesh.free_tangents()
    n, t = normals.reshape(-1, 3), tangent.reshape(-1, 3)
    return ~(
        (np.abs(np.linalg.norm(n, axis=1) - 1) < 1e-3)
        & (np.abs(np.linalg.norm(t, axis=1) - 1) < 1e-3)
        & (np.abs((n * t).sum(axis=1)) < 2e-3)
    )


def validate_tangents(mesh, reference):
    """Keep the authored normals unless a collapsed corner cancels the MikkTSpace frame."""
    smooth = np.ones(len(mesh.polygons), dtype=bool)
    # Near grazing angles the FBX writer's conversion to centimetres can change
    # the tangent. Evaluate both units without touching the source positions.
    face_n = np.empty(len(smooth) * 3, dtype=np.float32)
    mesh.polygons.foreach_get("normal", face_n)
    face_n = face_n.reshape(-1, 1, 3)
    grazing = np.abs((face_n * reference.reshape(-1, 3, 3)).sum(axis=2)).min(axis=1) < 0.03
    pos = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
    mesh.vertices.foreach_get("co", pos)
    for _ in range(5):
        cm = mesh.copy()
        try:
            cm.vertices.foreach_set("co", pos * 100.0)
            cm.update()
            errors = bad_surface_corners(cm) | bad_surface_corners(mesh)
        finally:
            bpy.data.meshes.remove(cm)
        bad = errors.reshape(-1, 3).any(axis=1) | (smooth & grazing)
        if not bad.any():
            return int((~smooth).sum())
        if not np.any(smooth & bad):
            break
        smooth[bad] = False
        mesh.polygons.foreach_set("use_smooth", smooth)
        mesh.update()
        local_n = reference.copy().reshape(-1, 3, 3)
        local_n[~smooth] = face_n[~smooth]
        mesh.normals_split_custom_set(local_n.reshape(-1, 3).tolist())
        mesh.update()
    raise ValueError(f"Invalid tangents on {mesh.name}: {bad.sum()} triangles")


def simplify(part, obj, opt):
    original = obj.data
    copies = [o for o in bpy.data.objects if o.type == "MESH" and o.data == original]
    source_slots = {o: [(slot.link, slot.material) for slot in o.material_slots] for o in copies}
    groups = [g.name for g in obj.vertex_groups]
    data = Source(original)
    keep, sections, vertices, remap, triangles, uv, normals, material_ids = [], {}, [], [], [], [], [], []
    offset = 0
    for index, mat in enumerate(original.materials):
        name = mat.name.split(".")[0].split("_")[-1]
        if name == "Gold" and part in {"Vest", "Armlets", "Cuffs"}:
            geo = embroidery(data, part, index)
        elif (part, name) in RIBBONS:
            geo = data.ribbons(part, name, index)
        else:
            geo = data.solid(part, name, index, SOLIDS[part][name], opt)
        if geo is None:
            raise ValueError(f"Lost {part}.{name}")
        points, src, tris, uvw, n = geo
        if not np.isfinite(points).all() or not np.isfinite(uvw).all() or not np.isfinite(n).all():
            raise ValueError(f"Non-finite geometry in {part}.{name}")
        # Keep vertex order, normals and UV transport identical across the three outfits.
        vertices.append(points)
        remap.append(src)
        triangles.append(tris + offset)
        uv.append(uvw)
        normals.append(n)
        material_ids.extend([len(keep)] * len(tris))
        sections[name] = len(tris)
        keep.append(index)
        offset += len(points)

    mesh = bpy.data.meshes.new(obj.name + "_Board")
    f = np.vstack(triangles)
    mesh.from_pydata(np.vstack(vertices).tolist(), [], f.tolist())
    mesh.update()
    for idx in keep:
        mesh.materials.append(original.materials[idx])
    mesh.polygons.foreach_set("material_index", np.asarray(material_ids, dtype=np.int32))
    mesh.polygons.foreach_set("use_smooth", np.ones(len(f), dtype=bool))
    corners = f.ravel()
    uvs = np.concatenate(uv)
    for i, layer in enumerate(original.uv_layers):
        dst = mesh.uv_layers.new(name=layer.name, do_init=False)
        values = uvs[corners, i, :]
        if i == 0:
            values = surface_coordinates(values)
        dst.data.foreach_set("uv", np.ascontiguousarray(values, dtype=np.float32).ravel())
    mesh.uv_layers.active_index = 0
    mesh.uv_layers[0].active_render = True
    mesh.update()
    mesh.normals_split_custom_set_from_vertices(np.vstack(normals).tolist())

    for attr in original.color_attributes:
        dest = mesh.color_attributes.new(name=attr.name, type=attr.data_type, domain=attr.domain)
        vid = np.concatenate(remap)
        if attr.domain == "CORNER":
            _, first = np.unique(data.vertex, return_index=True)
            vid = first[vid[corners]]
        rgba = vectorized(attr.data, "color", 4, np.float32)[vid]
        dest.data.foreach_set("color", np.ascontiguousarray(rgba).ravel())
    buckets = defaultdict(list)
    for new, old in enumerate(np.concatenate(remap)):
        for member in original.vertices[int(old)].groups:
            if member.weight > 0:
                buckets[(member.group, member.weight)].append(new)
    for ob in copies:
        ob.data = mesh
        for i, j in enumerate(keep):
            link, material = source_slots[ob][j]
            ob.material_slots[i].link = link
            if link == "OBJECT":
                ob.material_slots[i].material = material
    if obj.vertex_groups:
        obj.vertex_groups.clear()
    for g in groups:
        obj.vertex_groups.new(name=g)
    for (idx, weight), indices in buckets.items():
        obj.vertex_groups[idx].add(indices, weight, "REPLACE")
    if mesh.validate(verbose=True):
        raise RuntimeError(f"Malformed game topology in {part}")
    mesh.update()
    if original.users == 0:
        bpy.data.meshes.remove(original)
    return sections, validate_tangents(mesh, np.vstack(normals)[corners])
