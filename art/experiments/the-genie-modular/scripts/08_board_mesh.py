"""Derive a 45k animated board LOD from the dressed Genie. The master remains immutable."""

from pathlib import Path
import hashlib
import importlib
import sys
import json

import bpy
from mathutils import Matrix
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
dress = importlib.import_module("03_dress_and_export_blender")
import thegenie_contract as pc
from board_surface import simplify
from board_bind import fix_bind_frame, check_fbx_surface
from board_reduce import Optimizer

FBX = pc.BASE / "export/board/fbx"
SOURCE = pc.WORK / "thegenie_dressed_master.blend"
OUT = pc.WORK / "TheGenie_Board.blend"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    master = digest(SOURCE)
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE))
    scene = bpy.context.scene
    arm = bpy.data.objects["ARM_Hero_Master"]
    assert len(arm.data.bones) == 69
    pieces = {m["id"]: bpy.data.objects[m["mesh"]] for m in pc.SPEC["modules"]}
    opt = Optimizer()
    meshes = {}
    for part, ob in pieces.items():
        expected = pc.BLEND["meshes"][ob.name]
        assert dress.check_mesh(ob, arm) == expected
        sections, facets = simplify(part, ob, opt)
        info = dress.check_mesh(ob, arm)
        assert info["slots"] == expected["slots"]
        assert info["tris"] == sum(sections.values())
        meshes[part] = dict(**info, sections=sections, flat_facets=facets)
        print(part, info["tris"], sections, flush=True)
    budget = dress.evaluate(pc.SPEC, meshes)
    totals = {k: v + budget["base"] for k, v in budget["triangles_by_skin"].items()}
    print("Outfits with pedestal", totals, flush=True)
    bpy.context.view_layer.update()
    bpy.context.preferences.filepaths.save_version = 0
    for ob in pieces.values():
        ob.hide_set(False)
        ob.hide_render = False
    props = [pieces[m["id"]] for m in pc.SPEC["modules"] if m["mode"] == "socket"]
    clips = dress.live(arm, pieces["Body"], props, board=True)
    lamp, smoke = pieces["Lamp"], pieces["Vortex"]
    points = [lamp.matrix_world @ v.co for v in lamp.data.vertices]
    assert abs(min(p.z for p in points) - dress.DECK) < 0.00005

    def surface(ob, xyz):
        return BVHTree.FromPolygons(xyz, [tuple(p.vertices) for p in ob.data.polygons], all_triangles=True)

    overlap = surface(lamp, points).overlap(surface(smoke, dress.points(smoke)))
    print("Physical lamp contact", len(overlap), flush=True)
    assert overlap and clips["Idle"]["clearance_mm"] > 7
    assert not any(v for row in clips.values() for k, v in row.items() if k.endswith("_intersections"))
    assert max(totals.values()) <= 45000
    for ob in pieces.values():
        ob.hide_render = ob.name.split("_", 2)[-1] in pc.SPEC["skins"][0]["hiddenParts"]
        ob.hide_set(ob.hide_render)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT))
    for ob in pieces.values():
        ob.hide_set(False)
        ob.hide_render = False
        ob.name += "_Board"
    for ob in props:
        ob.parent = None
        ob.parent_type = "OBJECT"
        ob.matrix_world = Matrix.Identity(4)
    arm.name = "Armature"
    sk = [ob.name for ob in pieces.values() if ob.name.startswith("SK_")]
    sm = [ob.name for ob in pieces.values() if ob.name.startswith("SM_")]
    FBX.mkdir(parents=True, exist_ok=True)
    dress.common.export_ue5_modular_fbxs_cm(
        scene, arm, pieces["Body"].name, sk, sm, FBX, ["__geometry_only__"]
    )
    adjustment = max(fix_bind_frame(FBX / (name + ".fbx")) for name in sk)
    for key, ob in pieces.items():
        check_fbx_surface(FBX / (ob.name + ".fbx"), meshes[key]["tris"])
    assert master == digest(SOURCE)
    report = dict(
        status="PASS",
        max_bind_correction=adjustment,
        master_sha256=master,
        board_sha256=digest(OUT),
        meshes=meshes,
        triangles_including_base=totals,
        lamp_contact=len(overlap),
        clips=clips,
        fbx_sha256={k: digest(FBX / (v.name + ".fbx")) for k, v in pieces.items()},
    )
    (pc.WORK / "board_build.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
    print("PASS TheGenie board", totals, flush=True)


if __name__ == "__main__":
    main()
