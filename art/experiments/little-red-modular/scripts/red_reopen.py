"""Reopen the packed editable scene without evaluating auto-run Python or saving changes."""

from pathlib import Path
import hashlib
import json
import sys

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from red_design import ROOT, CLIPS, MESH, SKINS, SURFACES, color
from red_output import write_text


def check_master():
    path = ROOT / "work/little_red_dressed_master.blend"
    initial = hashlib.sha256(path.read_bytes()).hexdigest()
    bpy.ops.wm.open_mainfile(filepath=str(path), use_scripts=False)
    scene = bpy.context.scene
    rig = bpy.data.objects["ARM_Hero_Master"]
    if (
        bpy.context.view_layer.objects.active != rig
        or not rig.select_get()
        or rig["LittleRedSkin"] != 0
        or rig.animation_data.action.name != "Anim_LittleRed_Idle"
        or scene.frame_current != 15
    ):
        raise ValueError("The scene must open on the editable rig, wearing Classic in Idle 15")
    if len(rig.data.bones) != 69 or scene.render.fps != 24 or scene.render.fps_base != 1:
        raise ValueError("Invalid rig timing")
    used = [im for im in bpy.data.images if im.users and im.source == "FILE"]
    if len(used) < 60 or bpy.data.libraries:
        raise ValueError("Missing packed inputs or external linked library")
    files = {}
    for im in used:
        if not im.packed_file or not im.packed_file.size or not min(im.size):
            raise ValueError(("Unpacked or empty", im.name, im.filepath))
        files[im.name] = im.packed_file.size
    actions = {}
    for key, spec in CLIPS.items():
        a = bpy.data.actions["Anim_LittleRed_" + key]
        bounds = list(a.frame_range)
        if bounds != [0, spec["frames"]] or not a.users:
            raise ValueError((a.name, bounds))
        actions[key] = bounds
    states = {}
    for pick in (0, 1, 2, 0):
        skin = SKINS[pick]
        rig["LittleRedSkin"] = pick
        rig.update_tag()
        bpy.context.view_layer.update()
        graph = bpy.context.evaluated_depsgraph_get()
        graph.update()
        hidden = sorted(key for key, name in MESH.items() if bpy.data.objects[name].hide_render)
        invisible = sorted(key for key, name in MESH.items() if bpy.data.objects[name].hide_viewport)
        if hidden != invisible or hidden != sorted(skin["hiddenParts"]):
            raise ValueError((skin["id"], hidden, invisible))
        dyes = {}
        for tag in SURFACES:
            if tag == "FurTip":
                continue
            tree = bpy.data.materials["MAT_LittleRed_" + tag].node_tree
            if tree.animation_data and any(not f.is_valid for f in tree.animation_data.drivers):
                raise ValueError(("Invalid material driver", tag))
            palette = next(n for n in tree.nodes if n.type == "RGB")
            actual = palette.outputs[0].default_value[:3]
            expected = tuple(min(1.0, 1.36 * ((c + 0.055) / 1.055) ** 2.4) for c in color(tag, skin["id"]))
            if max(abs(x - y) for x, y in zip(actual, expected)) > 0.00001:
                raise ValueError((tag, actual, expected))
            dyes[tag] = [round(v, 5) for v in actual]
            if tag == "Apron":
                motif = next(n for n in tree.nodes if n.type == "MIX_RGB" and n.blend_type == "MIX")
                if abs(motif.inputs[0].default_value - int(pick == 2)) > 0.00001:
                    raise ValueError("Stale apron embroidery")
        picked = dict(
            hidden=hidden,
            checked_dyes=len(dyes),
            palette_sha256=hashlib.sha256(json.dumps(dyes, sort_keys=True).encode()).hexdigest(),
            village_motif=pick == 2,
        )
        if states.setdefault(skin["id"], picked) != picked:
            raise ValueError("Failed to restore Classic")
    if hashlib.sha256(path.read_bytes()).hexdigest() != initial:
        raise ValueError("Master changed")
    result = dict(
        status="PASS",
        master_sha256=initial,
        blender=bpy.app.version_string,
        linked_libraries=0,
        unpacked_used_files=0,
        packed_images=len(files),
        packed_bytes=sum(files.values()),
        bones=len(rig.data.bones),
        fps=scene.render.fps,
        action_ranges=actions,
        default_frame=15,
        states=states,
        sequence=[0, 1, 2, 0],
        auto_run_scripts=False,
    )
    write_text(
        ROOT / "work/reopen_qa.json", json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    print("Verified packed master", initial, len(files), len(actions), flush=True)


if __name__ == "__main__":
    check_master()
