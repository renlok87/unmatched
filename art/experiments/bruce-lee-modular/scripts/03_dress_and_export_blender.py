"""Construct all three Bruce Lee outfits over the animated MetaHuman. Export in centimetres."""

import json
from pathlib import Path
import sys
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from studio import (
    WORK,
    SCRATCH,
    TEX,
    ROOT,
    REPO,
    SPEC,
    write_json,
    check,
    active,
    UP,
    digest,
    v3,
    weights,
    bind,
)
from wardrobe import panels, area
from needlework import rest, surface_maps, pose
from accessories import wraps, sash
from footwork import footwear, pedestal
from inspection import inspect
from effects import combat_meshes
from ensemble import CLIPS, PARTS
from mathutils import Matrix
from PIL import Image
from studio import MH


def build_panels():
    bpy.ops.wm.open_mainfile(filepath=str(WORK / "bruce_body_animated.blend"))
    arm = bpy.data.objects["ARM_Hero_Master"]
    rest(arm)
    body = bpy.data.objects["SK_BruceLee_Body"]
    audit = {"clearance": {}, "bakes": []}
    panels(body, arm, audit)
    write_json(SCRATCH / "panels.json", audit)
    bpy.ops.wm.save_as_mainfile(filepath=str(SCRATCH / "panels.blend"))
    surface_maps()


def finish_wardrobe():
    bpy.ops.wm.open_mainfile(filepath=str(SCRATCH / "panels.blend"))
    arm = bpy.data.objects["ARM_Hero_Master"]
    body = bpy.data.objects["SK_BruceLee_Body"]
    rest(arm)
    report = json.loads((SCRATCH / "panels.json").read_text(encoding="utf8"))
    wraps(body, arm, report)
    sash(bpy.data.objects["SK_BruceLee_KungFuPants"], body, arm, report)
    footwear(arm, True)
    footwear(arm, False)
    area(body)
    write_json(SCRATCH / "trialfit.json", report)
    bpy.ops.wm.save_as_mainfile(filepath=str(SCRATCH / "worn.blend"))


def assemble(sample=False):
    bpy.ops.wm.open_mainfile(filepath=str(SCRATCH / "worn.blend"))
    arm = bpy.data.objects["ARM_Hero_Master"]
    rest(arm)
    parts = {key: bpy.data.objects["SK_BruceLee_" + key] for key in ["Body", *PARTS]}
    for key in ("Tracksuit", "MandarinShirt"):
        obj = parts[key]
        bind(obj, arm, weights(obj))
    from tailoring import fit_motion
    import lining

    report = json.loads((SCRATCH / "trialfit.json").read_text(encoding="utf8"))
    fit_motion(arm, parts, report)
    lining.fit(arm, parts, report)
    lift = UP * SPEC["anatomy"]["pedestal_height_m"]
    active(arm)
    bpy.ops.object.mode_set(mode="EDIT")
    for b in arm.data.edit_bones:
        if b.name != "root":
            b.head += lift
            b.tail += lift
    bpy.ops.object.mode_set(mode="OBJECT")
    for obj in parts.values():
        obj.data.transform(Matrix.Translation(lift))
        obj.data.update()
    parts["Pedestal"] = pedestal()
    parts["Impact"], parts["Embers"] = combat_meshes()
    bpy.context.view_layer.update()
    audit = inspect(arm, parts, report, full=not sample)
    write_json(SCRATCH / "preflight.json", audit)
    if sample:
        return
    if audit["blockers"]:
        write_json(WORK / "blend_qa_audit.json", audit)
        raise RuntimeError(audit["blockers"])
    with Image.open(MH / "textures/MH_SkinMicroNormal.tga") as dermal:
        dermal.convert("RGB").save(TEX / "T_BruceLee_Dermal_Normal_DX.png")
    folder = ROOT / "export/fbx"
    socket = {
        "hand.R": {
            "parent_bone": "hand_r",
            "world_rest_pos_m": v3(arm.data.bones["hand_r"].head_local),
            "world_rest_rot_deg": [0, 0, 0],
        }
    }
    write_json(folder / "sockets_ue5.json", socket)
    pose(arm)
    for key, obj in parts.items():
        if key not in ("Hair", "Body", "Tracksuit", "Sneakers", "Pedestal"):
            obj.hide_set(True)
            obj.hide_render = True
    bpy.ops.wm.save_as_mainfile(filepath=str(WORK / "bruce_lee_dressed.blend"))
    for obj in parts.values():
        obj.hide_set(False)
        obj.hide_render = False
    rest(arm)
    arm.name = "Armature"
    sys.path.insert(0, str(REPO / ".agents/skills/character-model-polish/scripts"))
    from modular_common_blender import export_ue5_modular_fbxs_cm
    from fbx_rest import rigid_bind

    sk = [o.name for o in parts.values() if o.name.startswith("SK_")]
    sm = [o.name for o in parts.values() if o.name.startswith("SM_")]
    an = ["Anim_BruceLee_" + key for key in CLIPS]
    export_ue5_modular_fbxs_cm(bpy.context.scene, arm, parts["Body"].name, sk, sm, folder, anim_names=an)
    audit["bind_pose"] = {name: rigid_bind(folder / (name + ".fbx")) for name in sk}
    audit["fbx_sha256"] = {name: digest(folder / (name + ".fbx")) for name in sk + sm + an}
    audit["texture_sha256"] = {f.stem: digest(f) for f in sorted(TEX.glob("T_BruceLee_*.png"))}
    check(len(audit["texture_sha256"]) >= 40, "Incomplete maps")
    write_json(WORK / "blend_qa_audit.json", audit)
    print("Exported", len(sk), len(sm), len(an), "skeleton, scenery and motion assets", flush=True)


if __name__ == "__main__":
    if "--preview-only" not in sys.argv:
        if "--from-worn" not in sys.argv:
            if "--from-panels" not in sys.argv:
                build_panels()
            finish_wardrobe()
        assemble("--sample" in sys.argv)
    if "--sample" not in sys.argv:
        from blender_showcase import build
        from panel_integrity import run as inspect_panels

        build()
        inspect_panels()
