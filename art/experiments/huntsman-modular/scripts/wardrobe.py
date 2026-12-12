"""Prepare the portable Blender master. Three scenes share one rig and one set of meshes."""

import hashlib
import json
from pathlib import Path
import sys

import bpy
from mathutils import Euler, Vector

BASE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(BASE / "scripts"), str(BASE.parents[2] / "tools/art/modular-swarm")]
from blender_runtime import bootstrap

bootstrap()
from lookdev import DATA, hidden
from studio import preview_material

FILE = BASE / "work/huntsman_dressed_master.blend"
REPORT = BASE / "work/master_readback.json"


def prepare():
    bpy.ops.wm.open_mainfile(filepath=str(FILE))
    source = bpy.context.scene
    if len(bpy.data.scenes) == 3 and source.get("wardrobe") == "classic":
        return
    sources = {entry["id"]: bpy.data.objects[entry["mesh"]] for entry in DATA["modules"]}
    arm = bpy.data.objects["ARM_Hero_Master"]
    for ordinal, (key, skin) in enumerate(DATA["skins"].items(), 1):
        label = f"{ordinal:02d}  {skin['label']}"
        if ordinal == 1:
            scene = source
            scene.name = label
        else:
            if label in bpy.data.scenes:
                raise RuntimeError("Wardrobe scenes already present, rebuild from stage 03")
            scene = bpy.data.scenes.new(label)
            scene.collection.objects.link(arm)
            scene.world = source.world
            for part, ob in sources.items():
                if part in hidden(key):
                    continue
                copy = ob.copy()
                copy.name = f"{ob.name}__{key}"
                scene.collection.objects.link(copy)
                copy.hide_render = False
                copy.hide_viewport = False
                if part in ("Body", "HairBare", "HairUnderCap", "Beard"):
                    continue
                for idx, slot in enumerate(copy.material_slots):
                    logical = copy.data.materials[idx].name.split(".")[0].removeprefix("MAT_Huntsman_")
                    slot.link = "OBJECT"
                    slot.material = preview_material(logical, key)
        scene["wardrobe"] = key
        scene["ownerHeroSlug"] = DATA["ownerHeroSlug"]
        scene["asset_id"] = DATA["asset_id"]
        scene.frame_start = 0
        scene.frame_end = 56
        scene.render.fps = 24
        scene.render.fps_base = 1.0
        scene.frame_set(15)
        scene.unit_settings.system = "METRIC"
        scene.unit_settings.scale_length = 1.0
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type != "VIEW_3D":
                continue
            space = area.spaces.active
            space.overlay.show_overlays = False
            space.shading.type = "MATERIAL"
            space.shading.studiolight_rotate_z = 0.6
            space.region_3d.view_rotation = Euler((1.462, 0.0, -0.103)).to_quaternion()
            space.region_3d.view_location = Vector((-0.066, 0, 1.049))
            space.region_3d.view_distance = 3.47
            space.region_3d.view_perspective = "PERSP"
    # Only pack images generated for this figure. The master opens without any scripts or mounts.
    for img in bpy.data.images:
        if img.source != "FILE" or img.users == 0 or not img.filepath:
            continue
        path = Path(bpy.path.abspath(img.filepath)).resolve()
        if not path.is_relative_to((BASE / "textures").resolve()) or not path.is_file():
            raise ValueError(f"Foreign or missing image in master: {path}")
        if not img.packed_file:
            img.pack()
        img.filepath = bpy.path.relpath(str(path))
    bpy.context.preferences.filepaths.save_version = 1
    bpy.ops.wm.save_as_mainfile(filepath=str(FILE), compress=True)


def readback():
    bpy.ops.wm.open_mainfile(filepath=str(FILE))
    arm = bpy.data.objects["ARM_Hero_Master"]
    assert len(arm.data.bones) == 69
    assert len(bpy.data.scenes) == 3
    assert bpy.context.scene["wardrobe"] == "classic"
    actions = {"Anim_Huntsman_" + k: d["frames"] for k, d in DATA["animation_library"]["clips"].items()}
    for name, duration in actions.items():
        assert tuple(bpy.data.actions[name].frame_range) == (0.0, float(duration))
    packed = []
    for im in bpy.data.images:
        if im.users and im.source == "FILE" and im.filepath:
            assert im.packed_file, im.name
            packed.append(im.name)
    assert packed
    results = {}
    for scene in bpy.data.scenes:
        key = scene["wardrobe"]
        assert scene.render.fps == 24
        visible = {}
        for ob in scene.objects:
            if ob.name.startswith(("SK_Huntsman_", "SM_Huntsman_")) and not ob.hide_render:
                origin = ob.name.split("__")[0]
                assert ob.data == bpy.data.objects[origin].data
                part = origin.split("_", 2)[2]
                assert all(slot.material is not None for slot in ob.material_slots)
                if ob.type == "MESH" and ob.name.startswith("SK_"):
                    assert any(m.type == "ARMATURE" and m.object == arm for m in ob.modifiers)
                if part == "Axe":
                    assert ob.parent == arm and ob.parent_type == "BONE" and ob.parent_bone == "hand_r"
                visible[part] = ob.name
        expected = {d["id"] for d in DATA["modules"]} - hidden(key)
        assert expected == set(visible), (expected, set(visible))
        results[key] = dict(scene=scene.name, visible=sorted(visible))
    assert set(results) == set(DATA["skins"])
    # Re-measure the saved prop and the rig rather than reporting authoring targets.
    audit_file = BASE / "work/blend_qa_audit.json"
    audit = json.loads(audit_file.read_text())
    assert audit["status"] == "PASS" and not audit["blockers"]
    for name, info in audit["meshes"].items():
        assert len(bpy.data.objects[name].data.loop_triangles) == info["triangles"], name
    bones = arm.data.bones
    audit["armature"] = dict(
        root_bones=[b.name for b in bones if not b.parent],
        deform_bone_count=sum(b.use_deform for b in bones),
        bone_count=len(bones),
    )
    audit["p0_failures"] = audit["blockers"]
    triangles = {m["id"]: audit["meshes"][m["mesh"]]["triangles"] for m in DATA["modules"]}
    audit["totals"] = dict(
        mesh_count=len(triangles),
        body_tris=triangles["Body"],
        wearable_tris=sum(v for k, v in triangles.items() if k not in ("Body", "Axe", "Pedestal")),
        prop_tris=triangles["Axe"],
        pedestal_tris=triangles["Pedestal"],
        per_skin_tris={k: sum(triangles[v] for v in results[k]["visible"]) for k in results},
    )
    from props import socket_frame

    frame = socket_frame(json.loads((BASE / "contract/grip.json").read_text()))
    frame.translation.z += DATA["anatomy"]["pedestal_height_m"]
    hand = arm.pose.bones["hand_r"]
    axe = bpy.data.objects["SM_Huntsman_Axe"]
    audit["animations"] = {}
    for label, info in audit["actions"].items():
        act = bpy.data.actions["Anim_Huntsman_" + label]
        arm.animation_data.action = act
        arm.animation_data.action_slot = act.slots[0]
        peak = 0.0
        for f in range(info["samples"]):
            bpy.context.scene.frame_set(f)
            expected = hand.matrix @ hand.bone.matrix_local.inverted() @ frame
            peak = max(peak, 100.0 * (axe.matrix_world.translation - expected.translation).length)
        assert peak < 0.001, (label, peak)
        audit["animations"][label] = dict(max_prop_drift_cm=round(peak, 7), samples=info["samples"])
    audit_file.write_text(json.dumps(audit, indent=2) + "\n", encoding="utf-8")
    report = dict(
        status="PASS",
        bones=69,
        armature=arm.name,
        packed_images=len(packed),
        scenes=results,
        actions=actions,
        fps=24,
        source=FILE.name,
    )
    with FILE.open("rb") as stream:
        report["sha256"] = hashlib.file_digest(stream, "sha256").hexdigest()
    REPORT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("Portable master readback", report, flush=True)


if __name__ == "__main__":
    prepare()
    readback()
