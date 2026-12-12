"""Derive the independent game meshes from the sealed 69-bone Huntsman master."""

from __future__ import annotations

from collections import defaultdict
import hashlib
import json
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils import Matrix

SCRIPTS = Path(__file__).resolve().parent
BASE = SCRIPTS.parent
OUT = BASE / "export/board"
FBX = OUT / "fbx"
WORK = BASE / "work"
MASTER = WORK / "huntsman_dressed_master.blend"
sys.path[:0] = [str(SCRIPTS), str(BASE.parents[2] / ".agents/skills/character-model-polish/scripts")]
from blender_runtime import bootstrap

bootstrap()
import modular_common_blender as common
from board_budget import SOLIDS, RIBBONS, TRIMS, OMIT
from board_reduce import Optimizer, Source
from board_bind import check_fbx_surface, fix_bind_frame
from lookdev import DATA
from mesh_audit import array, evaluate, mesh_details


def read(path):
    return json.loads(path.read_text("utf-8-sig"))


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def key(mat):
    return mat.name.removeprefix("MAT_Huntsman_").split(".")[0]


def bending(arm, pieces):
    """Measure how the wool panels and the trouser knees deform relative to bind pose."""
    scene = bpy.context.scene
    deps = bpy.context.evaluated_depsgraph_get()
    original = arm.animation_data.action
    frame = scene.frame_current
    arm.data.pose_position = "POSE"
    offsets = {p: [] for p in ("Coat", "Trousers")}
    for name, sample in (("DeathSettle", 32), ("DeathSettle", 19.5), ("WalkCycle", 6)):
        clip = bpy.data.actions["Anim_Huntsman_" + name]
        arm.animation_data.action = clip
        arm.animation_data.action_slot = clip.slots[0]
        scene.frame_set(int(sample), subframe=sample % 1)
        for name, changes in offsets.items():
            obj = pieces[name]
            changes.append(array(obj.evaluated_get(deps).data) - array(obj.data))
    arm.animation_data.action = original
    if original:
        arm.animation_data.action_slot = original.slots[0]
    scene.frame_set(frame)
    return {p: np.column_stack(values) for p, values in offsets.items()}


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
            raise ValueError("Missing surface coordinates")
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


def simplify(part, obj, opt, motion):
    original = obj.data
    copies = [o for o in bpy.data.objects if o.type == "MESH" and o.data == original]
    source_slots = {o: [(slot.link, slot.material) for slot in o.material_slots] for o in copies}
    groups = [g.name for g in obj.vertex_groups]
    data = Source(original, motion)
    keep, sections, vertices, remap, triangles, uv, normals, material_ids = [], {}, [], [], [], [], [], []
    offset = 0
    for index, mat in enumerate(original.materials):
        name = key(mat)
        if name in OMIT.get(part, ()):
            continue
        if (part, name) in RIBBONS:
            geo = data.ribbons(part, name, index)
        elif (part, name) in TRIMS:
            geo = data.trim(part, name, index, opt)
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


def write_fbx(arm, pieces):
    prop = pieces["Axe"]
    prop.parent = None
    prop.matrix_world = Matrix.Identity(4)
    for ob in pieces.values():
        ob.hide_viewport = ob.hide_render = False
        ob.hide_set(False)
        for slot in ob.material_slots:
            slot.link = "DATA"
    arm.hide_render = False
    arm.name = "Armature"
    # The game takes all motion from the seven existing native sequences.
    # Keep the original action names in the saved board file, skip re-exporting them.
    for ob in pieces.values():
        ob.name += "_Board"
    sk = [x.name for x in pieces.values() if x.name.startswith("SK_")]
    sm = [x.name for x in pieces.values() if x.name.startswith("SM_")]
    common.export_ue5_modular_fbxs_cm(
        bpy.context.scene, arm, pieces["Body"].name, sk, sm, FBX, ["__geometry_only__"]
    )
    if not all((FBX / (n + ".fbx")).stat().st_size > 1024 for n in sk + sm):
        raise ValueError("Incomplete FBX output")
    return max(fix_bind_frame(FBX / (n + ".fbx")) for n in sk)


def main():
    FBX.mkdir(parents=True, exist_ok=True)
    master_digest = digest(MASTER)
    if master_digest != read(WORK / "master_readback.json")["sha256"]:
        raise ValueError("Unexpected source master")
    bpy.ops.wm.open_mainfile(filepath=str(MASTER))
    arm = bpy.data.objects["ARM_Hero_Master"]
    parts = {m["id"]: bpy.data.objects[m["mesh"]] for m in DATA["modules"]}
    opt = Optimizer()
    motion = bending(arm, parts)
    details = {}
    for part, ob in parts.items():
        sections, hard_facets = simplify(part, ob, opt, motion.get(part))
        ob.data.calc_loop_triangles()
        stats = mesh_details(ob, arm)
        print("Board", part, stats["triangles"], sections, flush=True)
        details[part] = {**stats, "sections": sections, "split_tangent_facets": hard_facets}
    bpy.context.view_layer.update()
    counts = {}
    for skin, outfit in DATA["skins"].items():
        counts[skin] = sum(v["triangles"] for p, v in details.items() if p not in outfit["hiddenParts"])
    print("Board totals including pedestal", counts, flush=True)
    report = dict(source_sha256=master_digest, meshes=details, triangles_including_base=counts)
    temporary = BASE / "scratch/game-eval.json"
    temporary.write_text(json.dumps(report, indent=2) + "\n")
    if (
        len(arm.data.bones) != 69
        or len(parts) != 15
        or any(
            v.get("zero_weight_verts")
            or v.get("invalid_bone_groups")
            or v.get("maximum_weight_error", 0) > 0.0001
            or v["nonfinite_uv"]
            or v["nan_verts"]
            or v.get("max_bone_influences", 0) > 4
            for v in details.values()
        )
    ):
        raise RuntimeError("Game rig integrity")
    # Art Hub takes the first .blend anywhere under export/ as the approved master.
    # Keep editable game geometry alongside the working files, FBXs under export/board.
    path = WORK / "huntsman_board.blend"
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(path))
    for ob in parts.values():
        ob.hide_viewport = False
        ob.hide_set(False)
    bpy.context.view_layer.update()
    actions, bounds = evaluate(bpy.context.scene, arm, parts, read(BASE / "contract/grip.json"))
    report.update(actions=actions, bounds_m=bounds)
    temporary.write_text(json.dumps(report, indent=2) + "\n")
    if max(counts.values()) > 45000 or details["Pedestal"]["triangles"] > 2500:
        raise RuntimeError(f"Over budget {counts}")
    if any(sum(row["triangle_intersections"].values()) for row in actions.values()):
        raise RuntimeError("Garment overlap")
    top = read(BASE / "contract/ue_manifest.json")["figureTopUU"]
    heights = {
        skin: round(
            max(b[1][2] for name, b in bounds.items() if name not in cfg["hiddenParts"])
            * 100
            * DATA["budgetUU"]
            / top,
            4,
        )
        for skin, cfg in DATA["skins"].items()
    }
    if not all(DATA["budgetMinUU"] <= height <= DATA["budgetMaxUU"] for height in heights.values()):
        raise RuntimeError(f"Figure bounds {heights}")
    for name, info in actions.items():
        if (
            info["min_grounded_vertices_per_boot"] < 6
            or info["max_sole_radius_cm"] > 51.3
            or any(abs(z - 21) > 0.01 for z in info["sole_min_cm"] + info["sole_max_cm"])
            or info["grip_edge_clearance_mm"] < 0
            or info["prop_min_z_cm"] <= 21
        ):
            raise ValueError(f"Invalid pose on {name}")
    if details["Pedestal"]["min_z_cm"] != 0 or details["Pedestal"]["max_z_cm"] != 21:
        raise ValueError("Pedestal contact")
    report["height_uu"] = heights
    report["max_bind_basis_adjustment"] = write_fbx(arm, parts)
    report["fbx_sha256"] = {id: digest(FBX / (ob.name + ".fbx")) for id, ob in parts.items()}
    for part, ob in parts.items():
        check_fbx_surface(FBX / (ob.name + ".fbx"), details[part]["triangles"])
    from prop_clearance import measure

    measure(path, WORK / "board_clearance.json")
    if digest(MASTER) != master_digest:
        raise RuntimeError("Source changed during game export")
    report.update(status="PASS", bones=69, board_sha256=digest(path))
    (WORK / "board_build.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
