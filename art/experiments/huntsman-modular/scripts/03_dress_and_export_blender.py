"""Assemble the isolated Huntsman wardrobe on the animated MHC and export in centimetres.
Default is a complete build. Local checkpoints can be reopened for a focused refit.
"""

from pathlib import Path
import json
import os
import sys

import bpy
from mathutils import Vector, Matrix

SCRIPTS = Path(__file__).resolve().parent
BASE = SCRIPTS.parent
REPO = BASE.parents[2]
WORK = BASE / "work"
FBX = BASE / "export/fbx"
sys.path[:0] = [str(SCRIPTS), str(REPO / ".agents/skills/character-model-polish/scripts")]
from blender_runtime import bootstrap

bootstrap()
import modular_common_blender as mcb
import numpy as np
import equipment
import finishes
import leatherwork
import pelts
import props
import studio
import tailoring
from coat_cloth import kaftan
from lookdev import DATA
from mesh_audit import audit, DECK, KEYS


def build():
    checkpoint = os.environ.get("HUNTSMAN_CHECKPOINT", "huntsman_body_animated")
    if checkpoint not in ("huntsman_body_animated", "patterns", "pelts", "assembly"):
        raise ValueError("Invalid wardrobe checkpoint")
    bpy.ops.wm.open_mainfile(filepath=str(WORK / (checkpoint + ".blend")))
    arm = bpy.data.objects["ARM_Hero_Master"]
    bones = {b.name: b.head_local.copy() for b in arm.data.bones}
    body = bpy.data.objects["SK_Huntsman_Body"]
    scene = bpy.context.scene
    scene.render.fps = 24
    scene.render.fps_base = 1.0
    finishes.library()
    if checkpoint == "huntsman_body_animated":
        pants = tailoring.trousers(arm, bones)
        coat = tailoring.jacket(arm, bones, False)
        tailoring.jacket(arm, bones, True)
        kaftan(scene, arm, body, pants, coat)
        bpy.ops.wm.save_as_mainfile(filepath=str(WORK / "patterns.blend"))
    if checkpoint in ("huntsman_body_animated", "patterns"):
        arm.data.pose_position = "REST"
        leatherwork.bracers(body, arm, bones)
        leatherwork.boots(arm, bones)
        pelts.beaver_cap(arm)
        pelts.ruff(arm)
        pelts.ruff(arm, True)
        (WORK / "fur_metrics.json").write_text(json.dumps(pelts.FUR_LOG, indent=2))
        arm.data.pose_position = "POSE"
        bpy.ops.wm.save_as_mainfile(filepath=str(WORK / "pelts.blend"))
    if checkpoint != "assembly":
        equipment.gear(arm)
        props.axe()
        props.pedestal()
        bpy.ops.wm.save_as_mainfile(filepath=str(WORK / "assembly.blend"))
    parts = {d["id"]: bpy.data.objects[d["mesh"]] for d in DATA["modules"]}
    # The lower MHC head includes the upper back and both trapezii. They are fully
    # covered by the shirt in every outfit. Retain the welded geometry underneath.
    forearm = [bones["hand_" + s] for s in ("l", "r")]
    for face in body.data.polygons:
        if face.material_index == 0 and (
            face.center.z < 1.561
            or (abs(face.center.x) > 0.078 and face.center.z < 1.599)
            or (face.center.y > 0.008 and face.center.z < 1.592)
        ):
            face.material_index = 1
        if face.material_index == 1:
            if min((face.center - p).length for p in forearm) < 0.073:
                face.material_index = 2
    # Skin data use only real native influences. Trim numerical residue created by
    # plane bisection and re-normalize the surviving four weights.
    for key, ob in parts.items():
        ob.hide_set(False)
        ob.hide_viewport = False
        ob.hide_render = False
        mcb.triangulate_ngons(ob)
        if "UVTile" not in ob.data.uv_layers:
            ob.data.uv_layers.new(name="UVTile", do_init=True)
            ob.data.uv_layers.active_index = 0
        if not ob.name.startswith("SK_"):
            continue
        for v in ob.data.vertices:
            items = sorted(((g.group, g.weight) for g in v.groups if g.weight > 0), key=lambda x: -x[1])
            if not items:
                raise RuntimeError(f"{ob.name} unweighted vertex {v.index}")
            if len(items) > 4 or abs(sum(w for i, w in items) - 1.0) > 0.00001:
                total = sum(w for i, w in items[:4])
                for i, w in items[4:]:
                    ob.vertex_groups[i].remove([v.index])
                for i, w in items[:4]:
                    ob.vertex_groups[i].add([v.index], w / total, "REPLACE")
        for mod in ob.modifiers:
            if mod.type == "ARMATURE":
                mod.use_deform_preserve_volume = False
    arm.data.pose_position = "POSE"
    return arm, parts


def lift(arm, objects):
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    for b in arm.data.edit_bones:
        if b.name == "root":
            continue
        b.head.z += DECK
        b.tail.z += DECK
    bpy.ops.object.mode_set(mode="OBJECT")
    for o in objects:
        xyz = np.empty(len(o.data.vertices) * 3, np.float32)
        o.data.vertices.foreach_get("co", xyz)
        xyz[2::3] += DECK
        o.data.vertices.foreach_set("co", xyz)
        o.data.update()
    bpy.context.view_layer.update()


def save_master(arm, parts):
    """Store the metre-scale model with the live prop and skin, independently of the FBX conversion."""
    studio.layout(arm, parts, "classic", "Idle", 15, True)
    grip = json.loads((BASE / "contract/grip.json").read_text())
    frame = props.socket_frame(grip)
    frame.translation.z += DECK
    prop = parts["Axe"]
    prop.parent = arm
    prop.parent_type = "BONE"
    prop.parent_bone = "hand_r"
    hand = arm.data.bones["hand_r"]
    prop.matrix_parent_inverse = (hand.matrix_local @ Matrix.Translation((0, hand.length, 0))).inverted()
    prop.matrix_basis = frame
    bpy.context.view_layer.update()
    axis = arm.pose.bones["hand_r"].matrix @ hand.matrix_local.inverted() @ frame
    if (prop.matrix_world.translation - axis.translation).length > 0.0001:
        raise RuntimeError("Axe bone attachment failed")
    arm.show_in_front = False
    arm.hide_render = True
    arm.data.display_type = "STICK"
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = parts["Body"]
    scene = bpy.context.scene
    scene.frame_set(15)
    bpy.ops.wm.save_as_mainfile(filepath=str(WORK / "huntsman_dressed_master.blend"))
    prop.parent = None
    prop.matrix_world = Matrix.Identity(4)
    for ob in parts.values():
        ob.hide_viewport = False
        ob.hide_render = False
        ob.hide_set(False)
        for slot in ob.material_slots:
            slot.link = "DATA"
    arm.hide_render = False


def export(arm, parts):
    grip = json.loads((BASE / "contract/grip.json").read_text())
    socket = dict(
        parent_bone="hand_r",
        world_rest_pos_m=list(Vector(grip["origin_m"]) + Vector((0, 0, DECK))),
        world_rest_fwd_b=grip["forward"],
        world_rest_up_b=grip["up"],
    )
    FBX.mkdir(parents=True, exist_ok=True)
    for path in (FBX, BASE / "contract"):
        (path / "sockets_ue5.json").write_text(json.dumps({"Socket_HandR_Axe": socket}, indent=2))
    # The UE FBX importer recognizes this wrapper and removes it, leaving root as bone zero.
    arm.name = "Armature"
    sk = [o.name for o in parts.values() if o.name.startswith("SK_")]
    sm = [o.name for o in parts.values() if o.name.startswith("SM_")]
    actions = ["Anim_Huntsman_" + k for k in KEYS]
    mcb.export_ue5_modular_fbxs_cm(
        bpy.context.scene,
        arm,
        sk_body_name=parts["Body"].name,
        sk_names=sk,
        sm_names=sm,
        fbx_dir=FBX,
        anim_names=actions,
    )
    for name in sk + sm + actions:
        if (FBX / (name + ".fbx")).stat().st_size < 1024:
            raise ValueError(name)
    print(f"Exported {len(sk)} SKs, {len(sm)} SMs and {len(actions)} animation files", flush=True)


def main():
    arm, parts = build()
    from wardrobe_ao import bake_contacts

    bake_contacts(bpy.context.scene, parts)
    lift(arm, [o for o in parts.values() if o.name.startswith("SK_")])
    audit(arm, parts)
    save_master(arm, parts)
    export(arm, parts)


if __name__ == "__main__":
    main()
