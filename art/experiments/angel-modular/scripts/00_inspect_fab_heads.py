#!/usr/bin/env python3
"""Step 2: Probe downloaded Fab.com realistic male head & hair candidates and render a side-by-side contact sheet!

Scans art/experiments/angel-modular/external_sources/{head_quantum,head_manneko,head_sculpt,hair_noedge},
writes work/fab_heads_probe.json, and renders work/head_candidates_preview.png in Blender 5.2 (Cycles CPU fast preview).
"""
import json
import math
from pathlib import Path

import bpy
from mathutils import Euler, Vector

SCRIPT_DIR = Path(__file__).resolve().parent
EXP_ROOT = SCRIPT_DIR.parent
EXT_ROOT = EXP_ROOT / "external_sources"
WORK_DIR = EXP_ROOT / "work"
PROBE_PATH = WORK_DIR / "fab_heads_probe.json"
PREVIEW_PATH = WORK_DIR / "head_candidates_preview.png"

SLOTS = ("head_quantum", "head_manneko", "head_sculpt", "hair_noedge")


def import_model(path: Path):
    ext = path.suffix.lower()
    if ext in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=str(path))
    elif ext == ".fbx":
        bpy.ops.import_scene.fbx(filepath=str(path))
    elif ext == ".obj":
        bpy.ops.wm.obj_import(filepath=str(path))
    else:
        raise ValueError(f"Unsupported: {ext}")


def find_models(slot_dir: Path):
    if not slot_dir.is_dir():
        return []
    out = []
    for ext in (".glb", ".fbx", ".gltf", ".obj"):
        for p in sorted(slot_dir.rglob(f"*{ext}")):
            if "__MACOSX" in p.parts or p.name.startswith("._"):
                continue
            out.append(p)
    return out


def world_bbox(objs):
    mins = Vector((1e9, 1e9, 1e9))
    maxs = Vector((-1e9, -1e9, -1e9))
    found = False
    for o in objs:
        if o.type != "MESH" or not o.data.vertices:
            continue
        found = True
        mw = o.matrix_world
        for corner in o.bound_box:
            p = mw @ Vector(corner)
            mins.x = min(mins.x, p.x)
            mins.y = min(mins.y, p.y)
            mins.z = min(mins.z, p.z)
            maxs.x = max(maxs.x, p.x)
            maxs.y = max(maxs.y, p.y)
            maxs.z = max(maxs.z, p.z)
    if not found:
        return None
    sz = maxs - mins
    return {
        "min": [round(mins.x, 4), round(mins.y, 4), round(mins.z, 4)],
        "max": [round(maxs.x, 4), round(maxs.y, 4), round(maxs.z, 4)],
        "size": [round(sz.x, 4), round(sz.y, 4), round(sz.z, 4)],
    }


def probe_slot(slot: str):
    slot_dir = EXT_ROOT / slot
    if not slot_dir.is_dir():
        return {"status": "MISSING_DIR"}
    all_files = sorted(
        str(p.relative_to(slot_dir))
        for p in slot_dir.rglob("*")
        if p.is_file() and "__MACOSX" not in p.parts and not p.name.startswith("._")
    )
    models = find_models(slot_dir)
    tex_files = [
        f for f in all_files
        if Path(f).suffix.lower() in (".png", ".jpg", ".jpeg", ".tga", ".tif", ".tiff", ".webp")
    ]
    if not models:
        return {"status": "NO_MODEL_FILE", "files": all_files[:40], "disk_textures": tex_files[:40]}

    # Pick most relevant model (prefer head/hair named file if multiple, else largest)
    head_named = [m for m in models if any(k in m.name.lower() for k in ("head", "face", "hair", "male", "man"))]
    primary = sorted(head_named or models, key=lambda p: p.stat().st_size, reverse=True)[0]

    bpy.ops.wm.read_factory_settings(use_empty=True)
    try:
        import_model(primary)
    except Exception as exc:
        return {"status": "IMPORT_ERROR", "model": str(primary.relative_to(slot_dir)), "error": str(exc), "models": [str(m.relative_to(slot_dir)) for m in models[:20]]}

    bpy.context.view_layer.update()
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    mesh_list = []
    tot_tris = 0
    for m in meshes:
        tr = sum(max(1, len(p.vertices) - 2) for p in m.data.polygons)
        tot_tris += tr
        mesh_list.append({
            "name": m.name,
            "verts": len(m.data.vertices),
            "tris": tr,
            "bbox": world_bbox([m]),
            "materials": [s.material.name if s.material else None for s in m.material_slots],
            "uvs": [u.name for u in m.data.uv_layers],
        })
    imgs = [
        {"name": im.name, "packed": im.packed_file is not None, "size": [int(im.size[0]), int(im.size[1])], "channels": int(im.channels), "filepath": im.filepath}
        for im in bpy.data.images if im.name != "Render Result"
    ]
    return {
        "status": "OK",
        "primary_model": str(primary.relative_to(slot_dir)),
        "all_models": [str(m.relative_to(slot_dir)) for m in models[:25]],
        "total_tris": tot_tris,
        "combined_bbox": world_bbox(meshes),
        "meshes": mesh_list[:25],
        "blender_images": imgs[:25],
        "disk_textures": tex_files[:40],
    }


def render_contact_sheet(probe: dict):
    """Render all valid head/hair candidates side-by-side normalized to uniform head bust height (0.35m)."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 24
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 560
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = str(PREVIEW_PATH)

    # Neutral dark studio world + 3-point lighting
    world = bpy.data.worlds.new("Studio")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.04, 0.045, 0.055, 1.0)
        bg.inputs[1].default_value = 0.8

    placed_xs = []
    spacing = 0.55
    valid_slots = [s for s in SLOTS if probe.get(s, {}).get("status") == "OK"]
    for idx, slot in enumerate(valid_slots):
        info = probe[slot]
        mpath = EXT_ROOT / slot / info["primary_model"]
        before = set(bpy.data.objects)
        try:
            import_model(mpath)
        except Exception:
            continue
        bpy.context.view_layer.update()
        added = [o for o in bpy.data.objects if o not in before]
        meshes = [o for o in added if o.type == "MESH" and len(o.data.vertices) > 0]
        if not meshes:
            continue

        # Normalize entire candidate into a ~0.36m bust centered at X = idx * spacing, Y = 0, Z = 0
        # If it's a full-body mesh (dz > 1.0m or dy > 1.0m), focus camera/crop on top 22% (head bust)!
        bb = world_bbox(meshes)
        bmin = Vector(bb["min"])
        bmax = Vector(bb["max"])
        sz = bmax - bmin
        max_dim = max(sz.x, sz.y, sz.z, 1e-4)

        parent_empty = bpy.data.objects.new(f"Slot_{slot}", None)
        scene.collection.objects.link(parent_empty)
        for o in added:
            if o.parent is None:
                o.parent = parent_empty

        # Check if full body (tall vertical Z >> X) -> frame head region at top
        cx = 0.5 * (bmin.x + bmax.x)
        cy = 0.5 * (bmin.y + bmax.y)
        is_full_body = sz.z > sz.x * 1.4 and sz.z > 0.6 and slot in ("head_quantum", "head_sculpt")
        if is_full_body:
            head_h = sz.z * 0.20
            scale = 0.34 / max(head_h, 1e-4)
            cz = bmax.z - head_h * 0.52
        else:
            scale = 0.34 / max_dim
            cz = 0.5 * (bmin.z + bmax.z)

        tx = (idx - (len(valid_slots) - 1) * 0.5) * spacing
        parent_empty.scale = Vector((scale, scale, scale))
        parent_empty.location = Vector((tx - cx * scale, -cy * scale, -cz * scale))
        placed_xs.append(tx)

    # Lights
    for lname, loc, rot_deg, energy, size in (
        ("Key",  (0.6, -1.8, 0.9), (62, 0, 18), 140.0, 0.8),
        ("Fill", (-1.1, -1.5, 0.4), (72, 0, -32), 65.0, 1.2),
        ("Rim",  (0.0, 1.4, 0.9), (120, 0, 0), 90.0, 1.0),
    ):
        ldata = bpy.data.lights.new(lname, type="AREA")
        ldata.energy = energy
        ldata.size = size
        lobj = bpy.data.objects.new(lname, ldata)
        lobj.location = Vector(loc)
        lobj.rotation_euler = Euler(tuple(math.radians(a) for a in rot_deg), "XYZ")
        scene.collection.objects.link(lobj)

    cam_d = bpy.data.cameras.new("Cam")
    cam_d.lens = 55.0
    cam_o = bpy.data.objects.new("Cam", cam_d)
    cam_o.location = Vector((0.0, -2.55, 0.04))
    cam_o.rotation_euler = Euler((math.radians(89.0), 0.0, 0.0), "XYZ")
    scene.collection.objects.link(cam_o)
    scene.camera = cam_o

    bpy.ops.render.render(write_still=True)
    print(f"[HEAD_PROBE] Rendered contact sheet -> {PREVIEW_PATH}", flush=True)


def main():
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    probe = {}
    for slot in SLOTS:
        print(f"[HEAD_PROBE] Inspecting {slot}...", flush=True)
        probe[slot] = probe_slot(slot)
    PROBE_PATH.write_text(json.dumps(probe, indent=2), encoding="utf-8")
    print(f"[HEAD_PROBE] Wrote {PROBE_PATH}", flush=True)
    render_contact_sheet(probe)


if __name__ == "__main__":
    main()
