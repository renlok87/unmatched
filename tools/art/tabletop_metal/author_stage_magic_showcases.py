"""Prepare separate high-detail meshes from the checked Tripo casts for the lobby."""

import argparse
import json
import sys
from math import pi
from pathlib import Path
from types import SimpleNamespace

import bpy
from mathutils import Matrix

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_tripo_cast_batch import CASTS, prepare_geometry, preview
from author_cobble_and_fog_casts import ROOT, core, digest

KEYS = ("SunWukong", "HarryHoudini", "BessHoudini", "TheGenie")


def build(key, downloads, out):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    preset = core.load_preset(ROOT / "blender/_tools/presets/UM_FBX_v1.json")
    rotation = core.export_rotation(preset)
    spec = CASTS[key]
    args = SimpleNamespace(source=downloads / spec["filename"], key=key)
    prepared = prepare_geometry(args, spec, scene, rotation)
    parts = tuple(prepared["parts"].values())
    body = parts[0]
    metal = bpy.data.materials.new("MAT_tripo_part_0")
    for part in parts:
        part.data.materials.clear()
        part.data.materials.append(metal)
    preview.select_active(scene, parts, body)
    if len(parts) > 1:
        bpy.ops.object.join()
    source_triangles = preview.triangle_count(body)
    if source_triangles > 240_000:
        modifier = body.modifiers.new("Lobby high detail", "DECIMATE")
        modifier.ratio = 240_000 / source_triangles
        modifier.use_collapse_triangulate = True
        bpy.ops.object.modifier_apply(modifier=modifier.name)
    body.name = body.data.name = f"SM_{key}_HP_Showcase"
    showcase_axes = Matrix.Rotation(-pi / 2, 4, "Z") @ rotation
    body.data.transform(Matrix.Scale(preset["temporary_data_scale"], 4) @ showcase_axes)
    target = out / f"{body.name}.fbx"
    restore = core.make_fbx_deterministic()
    try:
        core.export_fbx(scene, target, (body,), body, {"MESH"}, preset)
    finally:
        restore()
    return {"source": prepared["sources"]["body"], "sourceTriangles": source_triangles,
            "lobbyTriangles": preview.triangle_count(body), "file": target.name, "sha256": digest(target)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("downloads", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    args.output.mkdir(parents=True, exist_ok=True)
    report = {key: build(key, args.downloads, args.output) for key in KEYS}
    (args.output / "showcase-report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
