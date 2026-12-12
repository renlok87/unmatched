"""Drape and detail Little Red's costume. Export only audited, socket-local artefacts."""

from pathlib import Path
import json
import os
import sys
import bpy
from mathutils import Matrix, Vector

S = Path(__file__).resolve().parent
sys.path.insert(0, str(S))
from red_output import write_text  # noqa: E402
from red_design import ROOT, MESH, SLOTS, CLIPS, SPEC  # noqa: E402

sys.path.insert(0, str(ROOT.parents[2] / "tools/art/modular-swarm"))
sys.path.insert(0, str(ROOT.parents[2] / ".agents/skills/character-model-polish/scripts"))
from core.env_bootstrap import bootstrap  # noqa: E402

bootstrap()
from red_cloth import cloth  # noqa: E402
from red_hands import prop_xf  # noqa: E402
from red_costume import dress  # noqa: E402
from red_props import basket, axe, pedestal, effects  # noqa: E402
from red_bake import cloth_bake, library  # noqa: E402
import modular_common_blender as mcb  # noqa: E402

WORK = ROOT / "work"
FBX = ROOT / "export/fbx"


def lift(rig, sk):
    bpy.ops.object.select_all(action="DESELECT")
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    off = Vector((0, 0, 0.21))
    snap = {b.name: (b.head.copy(), b.tail.copy()) for b in rig.data.edit_bones}
    for b in rig.data.edit_bones:
        if b.name != "root":
            a, c = snap[b.name]
            b.head = a + off
            b.tail = c + off
    bpy.ops.object.mode_set(mode="OBJECT")
    for obj in sk:
        obj.data.transform(Matrix.Translation(off), shape_keys=True)
        obj.data.update()
    bpy.context.view_layer.update()


def sockets():
    spec = json.loads((ROOT / "contract/sockets_rest.json").read_text())
    for q in spec.values():
        q["world_rest_pos_m"][2] += 0.21
    write_text((FBX / "sockets_ue5.json"), json.dumps(spec, indent=2) + "\n", encoding="utf-8")
    return spec


def build():
    bpy.ops.wm.open_mainfile(filepath=str(WORK / "little_red_animated.blend"))
    rig = bpy.data.objects["ARM_Hero_Master"]
    scene = bpy.context.scene
    if scene.world is None:
        scene.world = bpy.data.worlds.new("Wool studio")
    scene.frame_set(15)
    sk = {key: bpy.data.objects[MESH[key]] for key in ("Body", "HairUnderHood", "HairBare")}
    for o in sk.values():
        o.hide_set(False)
    from red_fit import comb

    for key in ("HairUnderHood", "HairBare"):
        comb(sk[key], key == "HairUnderHood")
    print("Begin cutting garment panels", flush=True)
    sk.update(dress(rig))
    print("Fitted", [(k, len(o.data.vertices)) for k, o in sk.items()], flush=True)
    fitting = os.environ.get("LITTLERED_FITTING") == "1"
    sk.update(cloth(rig, sk["Body"], sk, None if fitting else cloth_bake))
    if not fitting:
        for name in ("Skirt", "Apron"):
            cloth_bake(sk[name], name)
        library()
    static = {"Axe": axe(), "Basket": basket(), "Pedestal": pedestal()}
    vfx = effects()
    for o in vfx:
        o.hide_render = True
        o.hide_set(True)
    lift(rig, sk.values())
    sock = sockets()
    scene.frame_set(15)
    for key in ("Axe", "Basket"):
        static[key].matrix_world = prop_xf(rig, sock[SPEC["sockets"][key]["socket"]])
    for key in ("HairBare", "WolfTrim"):
        sk[key].hide_render = True
        sk[key].hide_set(True)
    # Covered feet and limbs stay in the intact body mesh for editing.
    m = sk["Body"].data.materials[3]
    nt = m.node_tree
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    nt.links.new(tr.outputs[0], nt.nodes.get("Material Output").inputs[0])
    for key, ob in {**sk, **static}.items():
        if ob.name != MESH[key] or len(ob.data.materials) != len(SLOTS[key]):
            raise ValueError((key, ob.name, [m.name for m in ob.data.materials]))
    bpy.ops.wm.save_as_mainfile(filepath=str(WORK / "little_red_dressed_master.blend"))
    return rig, sk, static, vfx


def main():
    rig, sk, static, vfx = build()
    if os.environ.get("LITTLERED_FITTING") == "1":
        return
    from red_verify import audit

    report = audit(rig, sk, static, vfx)
    if report["status"] != "PASS":
        write_text((WORK / "blend_qa_audit.json"), json.dumps(report, indent=2) + "\n", encoding="utf-8")
        raise RuntimeError(report["p0_failures"])
    for o in list(sk.values()) + vfx:
        o.hide_set(False)
        o.hide_render = False
    for key in ("Axe", "Basket"):
        static[key].matrix_world = Matrix.Identity(4)
    # UE recognises this wrapper name and removes the FBX scene node above root.
    rig.name = "Armature"
    sm_names = [o.name for o in [*static.values(), *vfx]]
    anim_names = ["Anim_LittleRed_" + k for k in CLIPS]
    mcb.export_ue5_modular_fbxs_cm(
        scene=bpy.context.scene,
        arm_obj=rig,
        sk_body_name=MESH["Body"],
        sk_names=[o.name for o in sk.values()],
        sm_names=sm_names,
        fbx_dir=FBX,
        anim_names=anim_names,
    )
    from red_fbx import exact_bind_pose

    report["bind_pose_precision"] = {k: exact_bind_pose(FBX / (o.name + ".fbx")) for k, o in sk.items()}
    for name in [*MESH.values(), *sm_names, *anim_names]:
        f = FBX / (name + ".fbx")
        if not f.is_file() or f.stat().st_size < 1024:
            raise RuntimeError(name)
    report["fbx"] = {p.name: p.stat().st_size for p in sorted(FBX.glob("*.fbx"))}
    # Mount dynamic outfit controls and hand-socket parents only in the editable
    # scene. They must not create extra FBX nodes, materials or exported actions.
    from red_preview import finish

    finish()
    write_text((WORK / "blend_qa_audit.json"), json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
