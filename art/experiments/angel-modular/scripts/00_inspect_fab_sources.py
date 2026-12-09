#!/usr/bin/env python3
"""Step 2: Fast headless Blender 5.2 inspection of downloaded Fab.com assets & animation rigs.

Scans art/experiments/angel-modular/external_sources/{coat,shirt,pants,boots,hair,hair_backup,sword,anims_combat,anims_base}
and writes art/experiments/angel-modular/work/fab_sources_probe.json.
"""
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

SCRIPT_DIR = Path(__file__).resolve().parent
EXP_ROOT = SCRIPT_DIR.parent
EXT_ROOT = EXP_ROOT / "external_sources"
OUT_PATH = EXP_ROOT / "work" / "fab_sources_probe.json"

MESH_SLOTS = ("coat", "shirt", "pants", "boots", "hair", "hair_backup", "sword")
ANIM_SLOTS = ("anims_combat", "anims_base")


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def import_model_file(path: Path):
    ext = path.suffix.lower()
    if ext in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=str(path))
    elif ext == ".fbx":
        bpy.ops.import_scene.fbx(filepath=str(path))
    elif ext == ".obj":
        bpy.ops.wm.obj_import(filepath=str(path))
    else:
        raise ValueError(f"Unsupported extension: {ext}")


def pick_primary_model(slot_dir: Path):
    if not slot_dir.is_dir():
        return None
    # Prefer GLB, then FBX, then GLTF, then OBJ
    for ext in (".glb", ".fbx", ".gltf", ".obj"):
        cands = sorted(slot_dir.rglob(f"*{ext}"))
        # Skip macOS metadata artifacts
        cands = [p for p in cands if "__MACOSX" not in p.parts and not p.name.startswith("._")]
        if cands:
            # Prefer largest file (usually full mesh vs preview/lod)
            cands.sort(key=lambda p: p.stat().st_size, reverse=True)
            return cands[0]
    return None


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
    size = maxs - mins
    return {
        "min": [round(mins.x, 4), round(mins.y, 4), round(mins.z, 4)],
        "max": [round(maxs.x, 4), round(maxs.y, 4), round(maxs.z, 4)],
        "size": [round(size.x, 4), round(size.y, 4), round(size.z, 4)],
    }


def inspect_mesh_slot(slot: str):
    slot_dir = EXT_ROOT / slot
    if not slot_dir.is_dir():
        return {"status": "MISSING_DIR"}

    all_files = sorted(
        str(p.relative_to(slot_dir))
        for p in slot_dir.rglob("*")
        if p.is_file() and "__MACOSX" not in p.parts and not p.name.startswith("._")
    )
    model_path = pick_primary_model(slot_dir)
    if model_path is None:
        return {"status": "NO_MODEL_FILE", "files": all_files}

    reset_scene()
    try:
        import_model_file(model_path)
    except Exception as exc:
        return {"status": "IMPORT_ERROR", "model": str(model_path.relative_to(slot_dir)), "error": str(exc), "files": all_files}

    bpy.context.view_layer.update()
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    arms = [o for o in bpy.data.objects if o.type == "ARMATURE"]

    mesh_info = []
    total_tris = 0
    for m in meshes:
        tris = sum(max(1, len(p.vertices) - 2) for p in m.data.polygons)
        total_tris += tris
        bb = world_bbox([m])
        mat_names = [s.material.name if s.material else None for s in m.material_slots]
        uv_names = [u.name for u in m.data.uv_layers]
        mesh_info.append({
            "name": m.name,
            "verts": len(m.data.vertices),
            "tris": tris,
            "bbox": bb,
            "materials": mat_names,
            "uvs": uv_names,
            "has_vgroups": len(m.vertex_groups) > 0,
        })

    images = []
    for img in bpy.data.images:
        if img.name == "Render Result":
            continue
        images.append({
            "name": img.name,
            "filepath": img.filepath,
            "packed": img.packed_file is not None,
            "size": [int(img.size[0]), int(img.size[1])],
            "channels": int(img.channels),
        })

    tex_files = [
        f for f in all_files
        if Path(f).suffix.lower() in (".png", ".jpg", ".jpeg", ".tga", ".tif", ".tiff", ".webp", ".exr")
    ]

    return {
        "status": "OK",
        "model": str(model_path.relative_to(slot_dir)),
        "total_tris": total_tris,
        "combined_bbox": world_bbox(meshes),
        "mesh_count": len(meshes),
        "meshes": mesh_info[:20],
        "armature_count": len(arms),
        "armature_bones": [len(a.data.bones) for a in arms],
        "blender_images": images[:30],
        "disk_textures": tex_files[:40],
        "all_files_count": len(all_files),
    }


def inspect_anim_slot(slot: str):
    slot_dir = EXT_ROOT / slot
    if not slot_dir.is_dir():
        return {"status": "MISSING_DIR"}

    fbxs = sorted(
        p for p in slot_dir.rglob("*.fbx")
        if "__MACOSX" not in p.parts and not p.name.startswith("._")
    )
    if not fbxs:
        return {"status": "NO_FBX"}

    rel_clips = [str(p.relative_to(slot_dir)) for p in fbxs]
    sample = fbxs[0]
    reset_scene()
    try:
        bpy.ops.import_scene.fbx(filepath=str(sample))
    except Exception as exc:
        return {"status": "IMPORT_ERROR", "sample": str(sample.relative_to(slot_dir)), "error": str(exc), "clips": rel_clips}

    bpy.context.view_layer.update()
    arms = [o for o in bpy.data.objects if o.type == "ARMATURE"]
    arm_info = None
    if arms:
        arm = arms[0]
        mw = arm.matrix_world
        bones = []
        for b in arm.data.bones:
            h = mw @ b.head_local
            t = mw @ b.tail_local
            bones.append({
                "name": b.name,
                "parent": b.parent.name if b.parent else None,
                "head_w": [round(h.x, 4), round(h.y, 4), round(h.z, 4)],
                "tail_w": [round(t.x, 4), round(t.y, 4), round(t.z, 4)],
            })
        act = arm.animation_data.action if arm.animation_data else None
        fr = [round(float(act.frame_range[0]), 2), round(float(act.frame_range[1]), 2)] if act else None
        arm_info = {
            "name": arm.name,
            "scale": [round(float(arm.scale.x), 5), round(float(arm.scale.y), 5), round(float(arm.scale.z), 5)],
            "bone_count": len(bones),
            "fps": bpy.context.scene.render.fps,
            "action_name": act.name if act else None,
            "frame_range": fr,
            "bones": bones,
        }

    return {
        "status": "OK",
        "clip_count": len(rel_clips),
        "clips": rel_clips,
        "sample": str(sample.relative_to(slot_dir)),
        "armature": arm_info,
    }


def main():
    report = {"meshes": {}, "anims": {}}
    for slot in MESH_SLOTS:
        print(f"[PROBE] Inspecting mesh slot: {slot}", flush=True)
        report["meshes"][slot] = inspect_mesh_slot(slot)
    for slot in ANIM_SLOTS:
        print(f"[PROBE] Inspecting anim slot: {slot}", flush=True)
        report["anims"][slot] = inspect_anim_slot(slot)

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"[PROBE] Wrote {OUT_PATH}", flush=True)


if __name__ == "__main__":
    main()
