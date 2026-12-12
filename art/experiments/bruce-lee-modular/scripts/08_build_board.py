"""Derive the independently switchable Bruce Lee board mesh from the frozen studio scene."""

import json
from pathlib import Path
import sys

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from studio import WORK, ROOT, SCRATCH, REPO, coords, write_json, check, digest
from ensemble import SPEC, PARTS, triangle_budget
from needlework import pose, rest
from board_geometry import Model
from inspection import measure_mesh

TEMP = SCRATCH / "board-opt"
BOARD = WORK / "bruce_lee_board.blend"
BOARD_FBX = ROOT / "export/board"


def expose(pieces):
    for obj in pieces.values():
        for key in ("hide_viewport", "hide_render"):
            obj.driver_remove(key)
            setattr(obj, key, False)
        obj.hide_set(False)
        for modifier in list(obj.modifiers):
            if modifier.type == "NODES":
                obj.modifiers.remove(modifier)
    bpy.context.view_layer.update()


def load(scene):
    bpy.ops.wm.open_mainfile(filepath=str(scene))
    pieces = {module["id"]: bpy.data.objects[module["mesh"]] for module in SPEC["modules"]}
    arm = bpy.data.objects["ARM_Hero_Master"]
    check(len(arm.data.bones) == 69 and len(pieces) == 10, "Incomplete rig")
    expose(pieces)
    rest(arm)
    return arm, pieces


def reduce():
    base = WORK / "bruce_lee_dressed.blend"
    preview = json.loads((WORK / "preview_qa.json").read_bytes())
    check(digest(base) == preview["sha256"], "Studio master changed")
    master = json.loads((WORK / "blend_qa_audit.json").read_bytes())
    arm, pieces = load(base)
    motion = {name: [] for name in pieces}
    for clip, at in [("LungeAttack", 7), ("DeathSettle", 28), ("DefenseBlock", 10)]:
        pose(arm, clip, at)
        for name, obj in pieces.items():
            if name not in {"Hair", "Pedestal"}:
                motion[name].append(coords(obj, True))
    rest(arm)
    limits = {}
    pins = ROOT / "contract/board_pins.json"
    if pins.is_file():
        limits = json.loads(pins.read_bytes())
        check(limits["master"] == preview["sha256"], "Stale topology corrections")
    report = {"master": preview["sha256"], "meshes": {}}
    maps = {}
    for name, obj in pieces.items():
        geo = Model(obj, name, motion[name])
        entry, selected = geo.reduce(arm, master, limits.get(name, ()))
        maps[name] = selected
        info = measure_mesh(obj, arm)
        check(
            not any(
                info.get(k, 0) for k in ("zero_weight", "bad_weight", "nonfinite_uv", "nonfinite_coordinates")
            ),
            name + " invalid geometry",
        )
        check(entry["tris"] == info["tris"], "triangle count")
        report["meshes"][name] = {**entry, **info}
    np.savez_compressed(TEMP / "selected.npz", **maps)
    report["budget"] = triangle_budget(report["meshes"])
    print("BUDGET", report["budget"], flush=True)
    write_json(TEMP / "reduction.json", report)
    pose(arm)
    for o in bpy.context.scene.objects:
        if o.type == "MESH" and o.name not in {p.name for p in pieces.values()}:
            bpy.data.objects.remove(o, do_unlink=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(TEMP / "candidate.blend"))
    return arm, pieces, report


def install_preview(arm, pieces):
    from blender_showcase import CONTROL, WRAPS, driver, evaluate, mask
    from ensemble import SKINS

    scene = bpy.context.scene
    scene[CONTROL] = 0
    scene[WRAPS] = False
    for key in PARTS:
        active = [i for i, k in enumerate(SKINS) if key in SPEC["skins"][k]["parts"]]
        if len(active) == len(SKINS):
            continue
        expression = " and ".join(f"outfit != {i}" for i in active)
        if key == "WristWraps":
            expression += " and not (outfit == 1 and wraps)"
        for attr in ("hide_viewport", "hide_render"):
            driver(pieces[key], attr, expression)
    mask(pieces["Body"])
    pose(arm)
    expected = evaluate()
    bpy.ops.wm.save_as_mainfile(filepath=str(BOARD))
    bpy.ops.wm.open_mainfile(filepath=str(BOARD))
    check(evaluate() == expected, "Board materials or wardrobe changed after reopen")
    return expected


def validate_scan(result):
    check(result["poses"] == 816 and not result["collisions"], "Incomplete or interfering board mesh")
    check(result["clips"]["LungeAttack"]["extension_frame"] == 7, "Contact drift")
    for key, n in {"Body": 1, "KungFuPants": 3, "MandarinShirt": 4, "Tracksuit": 5, "WristWraps": 4}.items():
        rec = result["topology"][key]
        check(
            not rec["nonmanifold_edges"] and len(rec["open_loops"]) == n and min(rec["open_loops"]) >= 12,
            key + " unexpected seam",
        )
    for key, c in result["clips"].items():
        frames = 1 if key == "Rest" else SPEC["animation_library"]["clips"][key]["frames"] * 4 + 1
        check(
            c["poses"] == frames
            and c["min_mm"] > 209.94
            and c["max_support_mm"] < 210.06
            and c["min_pad"] >= 2,
            key + " ground support",
        )
        check(
            c["slip_mm"] <= 0.25 and c["furthest_radius_mm"] < 527.1 and c["hand_floor_mm"] > 0,
            key + " grounding",
        )
        check(key == "WalkCycle" or c["max_floor_mm"] < 210.10, key + " stance")


def export(report):
    from panel_integrity import exported_faces
    from board_fit import triangles
    from fbx_rest import rigid_bind

    sys.path.insert(0, str(REPO / ".agents/skills/character-model-polish/scripts"))
    from modular_common_blender import export_ue5_modular_fbxs_cm

    arm, pieces = load(BOARD)
    arm.name = "Armature"
    sk = [o.name for o in pieces.values() if o.type == "MESH" and o.name.startswith("SK_")]
    sm = [pieces["Pedestal"].name]
    check(len(sk) == 9, "Board module count")
    # The game keeps all seven original sequences. Only mesh FBXs leave this stage.
    export_ue5_modular_fbxs_cm(
        bpy.context.scene, arm, pieces["Body"].name, sk, sm, BOARD_FBX, anim_names=iter(())
    )
    report["bind_pose"] = {n: rigid_bind(BOARD_FBX / (n + ".fbx")) for n in sk}
    report["fbx_sha256"] = {n: digest(BOARD_FBX / (n + ".fbx")) for n in sk + sm}
    arm, pieces = load(BOARD)
    for k, obj in pieces.items():
        if k == "Pedestal":
            continue
        fb = exported_faces(obj, BOARD_FBX / (obj.name + ".fbx"))
        check(np.array_equal(fb, triangles(obj)), "Triangle order differs from audited topology " + k)
    report["fbx_topology_and_weights"] = True


def finish(arm, pieces, report, scan):
    limits = report["budget"]
    peak = max(limits["peak"], limits["optional_dragon_wraps"]) + limits["base"]
    check(peak <= 80000, "Exceeded board geometry budget")
    validate_scan(scan)
    report["fit"] = scan
    report["skins"] = install_preview(arm, pieces)
    report["board_sha256"] = digest(BOARD)
    report["pins_sha256"] = digest(ROOT / "contract/board_pins.json")
    export(report)
    report.update(status="PASS", p0=0, hero="BruceLee")
    write_json(WORK / "board_blender.json", report)
    print("Bruce Lee Blender board PASS", peak, "including base")


def main():
    from board_fit import inspect

    if "--audit" in sys.argv:
        arm, pieces = load(TEMP / "candidate.blend")
        inspect(arm, pieces, "--quick" in sys.argv)
        return
    arm, pieces, report = reduce()
    if "--fit-only" in sys.argv or "--quick" in sys.argv:
        inspect(arm, pieces, "--quick" in sys.argv)
        return
    if "--export-check" in sys.argv:
        install_preview(arm, pieces)
        export(report)
        print("FBX preflight complete")
        return
    finish(arm, pieces, report, inspect(arm, pieces))


if __name__ == "__main__":
    main()
