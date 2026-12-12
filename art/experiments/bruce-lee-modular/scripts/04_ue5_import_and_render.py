"""UE 5.9 import, local material build and live studio plates. Use -ExecutePythonScript."""

import json
import math
import os
from pathlib import Path
import re
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[4] / ".agents/skills/character-model-polish/scripts"))
import modular_common_ue5 as mc
from ensemble import ROOT, MESHES, MATS, ANIM, LEVEL, SHOTS, SKINS, CLIPS, modular, resolve
from live import FBX, WORK, V, R, asset, digest, require, state, protect, project, Player, foot_pad
from ue_materials import textures, instances
from core_capture import Capture

PLATE_NAMES = list(SHOTS)
STAGE = ROOT / "scratch/studio"
STAGE.mkdir(parents=True, exist_ok=True)


def import_geometry(report):
    rig = None
    meshes = {}
    for key, record in report["meshes"].items():
        name = record["name"]
        sk = name.startswith("SK_")
        path = FBX / (name + ".fbx")
        require(digest(path) == report["fbx_sha256"][name], name + " stale FBX")
        obj = mc.import_fbx(
            path,
            MESHES,
            name,
            "skeletal" if sk else "static",
            skeleton=rig if sk else None,
            create_phys=key == "Body",
        )
        if sk:
            require(mc.ensure_lod0_lock(obj) == 1, "LOD count " + name)
            if key == "Body":
                rig = obj.get_editor_property("skeleton")
                require(str(rig.get_path_name()).startswith(MESHES + "/"), "Non-local skeleton")
            require(obj.get_editor_property("skeleton") == rig, "Different rig: " + key)
        else:
            editor = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
            if editor.get_lod_count(obj) > 1:
                editor.remove_lods(obj)
            require(editor.get_lod_count(obj) == 1, "Static mesh LOD count " + name)
        meshes[key] = obj
    for key in CLIPS:
        name = "Anim_BruceLee_" + key
        path = FBX / (name + ".fbx")
        require(digest(path) == report["fbx_sha256"][name], name + " stale FBX")
        seq = mc.import_fbx(path, ANIM, name, "anim", skeleton=rig)
        require(
            abs(seq.get_play_length() - report["clips"][key]["duration_sec"]) < 0.002,
            f"{key} timing {seq.get_play_length()}",
        )
        if key == "LungeAttack":
            mc.attach_s08_contact_notify(seq, frame=7, fps=24.0)
        mc.save_asset(seq)
    mc.save_asset(rig)
    return meshes


def apply_materials(meshes, report):
    tex = textures(report)
    m = instances(tex)
    for key, obj in meshes.items():
        expected = report["meshes"][key]["slots"]
        attr = "materials" if isinstance(obj, u.SkeletalMesh) else "static_materials"
        slots = obj.get_editor_property(attr)
        actual = [str(s.get_editor_property("material_slot_name")).removeprefix("BL_") for s in slots]
        print("[BruceLee] slots", key, actual, "ordered", expected, flush=True)
        require(len(actual) == len(expected), f"Missing material on {key}")
        if actual != expected:
            require(set(actual) == set(expected), f"Unexpected material order {key}: {actual}")
            report["meshes"][key]["slots"] = actual
        mc.bind_base_mesh_materials(obj, [m[resolve(s, "classic")] for s in actual])
    return list(tex), [mi.get_name() for mi in m.values()]


def level_setup():
    levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
    if mc.EAL.does_asset_exist(LEVEL):
        require(mc.EAL.delete_asset(LEVEL), "Could not replace the Bruce Lee preview level")
    require(levels.new_level(LEVEL), "Showcase creation failed")
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    require(str(world.get_name()) == LEVEL.split("/")[-1], "Refusing to save any other world")
    mc.setup_clean_studio_v2(MATS)
    contact = mc.begin_mat(
        MATS,
        "M_BruceLee_TableContact",
        blend_mode=u.BlendMode.BLEND_TRANSLUCENT,
        shading_model=u.MaterialShadingModel.MSM_UNLIT,
        skel=False,
    )
    g = mc.MatGraph(contact)
    falloff = g.custom(
        "Board contact",
        u.CustomMaterialOutputType.CMOT_FLOAT1,
        ("UV",),
        "float d=2*length(UV-.5); return .53*(1-smoothstep(.52,1,d))+.30*(1-smoothstep(.61,.86,d));",
        -180,
        0,
    )
    g.conn(g.uv(0, -460, 0), "", falloff, "UV")
    g.prop(falloff, "", u.MaterialProperty.MP_OPACITY)
    g.prop(
        g.vector("Occlusion", (0.003, 0.004, 0.008, 1), -150, -170),
        "RGB",
        u.MaterialProperty.MP_EMISSIVE_COLOR,
    )
    mc.MEL.recompile_material(contact)
    mc.save_asset(contact)
    bg = asset(MATS + "/M_Studio_Backdrop")
    wall = mc.make_mi(MATS, "MI_BruceLee_StudioWall", bg, vectors={"BgColor": (0.064, 0.065, 0.07, 1)})
    floor = mc.make_mi(MATS, "MI_BruceLee_StudioFloor", bg, vectors={"BgColor": (0.080, 0.081, 0.089, 1)})
    for a in u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors():
        name = a.get_actor_label()
        if name == "Studio_Floor":
            a.set_actor_location(V(0, 0, -25), False, False)
            a.set_actor_scale3d(V(55, 170, 0.5))
            a.static_mesh_component.set_material(0, floor)
        if name == "Studio_Backdrop":
            a.set_actor_location(V(-493, 0, 330), False, False)
            a.set_actor_scale3d(V(0.5, 190, 40))
            a.static_mesh_component.set_material(0, wall)
        if name == "Studio_BackdropWash":
            a.light_component.set_editor_property("intensity", 15.0)
        if name == "Studio_KeyLight":
            a.set_actor_rotation(u.MathLibrary.find_look_at_rotation(V(282, -349, 372), V(0, 0, 97)), False)
            a.light_component.set_editor_property("intensity", 6.25)
            a.light_component.set_editor_property("light_color", u.Color(255, 249, 243, 255))
            a.light_component.set_editor_property("light_source_angle", 5.0)
            a.light_component.set_editor_property("shadow_bias", 0.21)
            a.light_component.set_editor_property("contact_shadow_length", 0.047)
        if name in ("Studio_BackKey", "Studio_WalkKey", "Studio_ActionKey"):
            a.light_component.set_editor_property("intensity", 13.5)
        if name == "Studio_CoolFill":
            a.light_component.set_editor_property("intensity", 11.0)
        if name == "Studio_FrontSoft":
            a.light_component.set_editor_property("intensity", 4.3)
    for label, source, target, power, width, height in [
        ("Catch", (130, -22, 188), (0, 0, 175), 1.36, 4, 4),
        ("Crown", (-78, 112, 301), (0, 0, 157), 10.2, 121, 41),
        ("Softbox", (185, 130, 225), (0, 0, 110), 1.9, 155, 201),
        ("Sweep", (585, 0, 521), (430, 0, 0), 28.0, 1630, 530),
        ("Wash", (-135, 0, 260), (-493, 0, 235), 15.0, 680, 370),
    ]:
        a = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(
            u.RectLight, V(*source), u.MathLibrary.find_look_at_rotation(V(*source), V(*target))
        )
        a.set_actor_label("BruceLee_" + label)
        c = a.light_component
        c.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
        c.set_editor_property("intensity_units", u.LightUnits.CANDELAS)
        c.set_editor_property("intensity", power)
        c.set_editor_property("source_width", width)
        c.set_editor_property("source_height", height)
        c.set_editor_property("attenuation_radius", 2000.0)
        c.set_editor_property("light_color", u.Color(239, 244, 255, 255))
        c.set_editor_property("cast_shadows", False)
    rim = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(
        u.DirectionalLight, V(-300, 134, 295), R(pitch=-20, yaw=151, roll=0)
    )
    rim.set_actor_label("BruceLee_Contour")
    rim.light_component.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    rim.light_component.set_editor_property("light_color", u.Color(202, 226, 255, 255))
    rim.light_component.set_editor_property("cast_shadows", False)
    rim.light_component.set_editor_property("intensity", 1.65)
    return levels, world


def studio(player, report):
    levels, world = level_setup()
    groups = {}

    def add(group, name, **kw):
        comp, actors = player.spawn(group + "_" + name, **kw)
        groups.setdefault(group, []).extend(actors)
        return comp

    for i, skin in enumerate(SKINS):
        add("gallery", skin, skin=skin, loc=(0, 140 * (1 - i), 0), yaw=-16)
    require(world.get_name() == LEVEL.split("/")[-1] and levels.save_current_level(), "Saving gallery failed")
    for i, yaw in enumerate((0, 90, 180, -42)):
        y = 135 * (1.5 - i)
        add("turn", str(i), loc=(0, y, 0), yaw=yaw - math.degrees(math.atan2(y, 1160)))
    for i, (clip, frame, yaw) in enumerate(
        [
            ("Idle", 15, 0),
            ("WalkCycle", 6, -15),
            ("LungeAttack", 7, 62),
            ("HitReact", 4, 28),
            ("DefenseBlock", 10, -17),
            ("DeathSettle", 29, 47),
            ("Victory", 25, -18),
        ]
    ):
        y = (3 - i) * 138 + {1: 13, 2: -16, 4: 5, 5: -3}.get(i, 0)
        add(
            "motion", clip, loc=(0, y, 0), yaw=yaw - math.degrees(math.atan2(y, 1420)), clip=clip, frame=frame
        )
    for i, skin in enumerate(SKINS):
        for j, orientation in enumerate([0, 180]):
            y = 121 * (2.5 - i * 2 - j) + 11 * (1 - i)
            add(
                "skins",
                skin + "_" + str(j),
                skin=skin,
                loc=(0, y, 0),
                yaw=orientation - math.degrees(math.atan2(y, 1250)),
            )
    add("combat", "contact", loc=(0, 128, 0), yaw=52, clip="LungeAttack", frame=7, fx="strike")
    add("combat", "hit", loc=(0, -18, 0), yaw=9, clip="HitReact", frame=4, fx="hit")
    add("combat", "ash", loc=(0, -171, 0), yaw=-12, clip="Idle", frame=12, fx="ash")
    front = add("portrait", "front", plinth=False)
    three = add("portrait3", "angle", yaw=-42, plinth=False)
    hands = add("hands", "guard", yaw=3.5, skin="fist_of_fury", plinth=False)
    footwear = add("gear", "footwear", yaw=11)

    def shot(label, res, eye, target, angle, group):
        return {"name": label, "res": res, "loc": eye, "tgt": target, "fov": angle, "visible_groups": {group}}

    def row(i, distance, width, group):
        file = PLATE_NAMES[i]
        return shot(
            file,
            SHOTS[file],
            (distance, 0, 128),
            (0, 0, 96),
            math.degrees(2 * math.atan(width / (2 * distance))),
            group,
        )

    def pair(c, a, b):
        return (c.get_socket_location(u.Name(a)) + c.get_socket_location(u.Name(b))) * 0.5

    def macro(group, c, anchors, d, width, dz):
        p = pair(c, *anchors)
        return shot(
            group + ".png",
            (1440, 1440),
            (p.x + d, p.y, p.z + dz + 2.2),
            (p.x, p.y, p.z + dz),
            math.degrees(2 * math.atan(width / (2 * d))),
            group,
        )

    def shoe_detail():
        ankle, forward = foot_pad(footwear, "r")
        other, _ = foot_pad(footwear, "l")
        outward = V(-forward.y, forward.x, 0)
        if (ankle.x - other.x) * outward.x + (ankle.y - other.y) * outward.y < 0:
            outward *= -1
        p = ankle + forward * 6.8
        p.z = 31.25
        view = p + forward * 55 + outward * 83 + V(0, 0, 36)
        return shot("gear.png", (1440, 1440), (view.x, view.y, view.z), (p.x, p.y, p.z), 19.6, "gear")

    shots = [
        row(0, 1160, 556, "turn"),
        macro("portrait", front, ("eye_l", "eye_r"), 127, 45, -5.1),
        macro("portrait3", three, ("eye_l", "eye_r"), 95, 35.8, -0.4),
        macro("hands", hands, ("hand_l", "hand_r"), 155, 76.2, 4.7),
        shoe_detail(),
        row(2, 1420, 974, "motion"),
        row(3, 1250, 768, "skins"),
        row(4, 960, 537, "combat"),
    ]
    report["shot_specs"] = [{k: v for k, v in s.items() if k != "visible_groups"} for s in shots]
    return world, shots, groups


def native_bind_poses(qa):
    # UE can silently recover an inconsistent FBX pose by synthesizing FbxSDKBindPose.
    # The report needs the original authored pose for each of the nine skeletal meshes.
    log = (WORK / "04.log").read_text(encoding="utf8", errors="replace")
    valid = re.findall(r"LogFbx: Valid bind pose for Pose \(([^)]+)\) - (SK_BruceLee_\w+)", log)
    poses = {mesh: name for name, mesh in valid}
    require(
        len(valid) == len(poses) == 9
        and poses.keys() == qa["bind_pose"].keys()
        and all(name.startswith(mesh) for mesh, name in poses.items())
        and not re.search(r"LogFbx: .*Not valid bind pose .* - Node SK_BruceLee_", log),
        "Missing or repaired source bind pose, inspect 04.log",
    )
    return poses


def run():
    project()
    qa = state()
    baseline = protect()
    mode = os.environ.get("BRUCE_UE_MODE", "rebuild")
    require(mode in ("rebuild", "materials", "recapture"), mode)
    if mode == "rebuild":
        meshes = import_geometry(qa)
    else:
        meshes = {k: asset(MESHES + "/" + record["name"]) for k, record in qa["meshes"].items()}
    output = WORK / "ue5_import_audit.json"
    previous = json.loads(output.read_text(encoding="utf8")) if output.exists() else {}
    if mode != "rebuild":
        require(
            previous.get("blend_sha256") == digest(WORK / "blend_qa_audit.json"),
            "Geometry or textures changed. Run a full rebuild",
        )
    if mode == "recapture":
        names = previous["textures"]
        instances_ = previous["instances"]
        for k, v in previous["slots"].items():
            qa["meshes"][k]["slots"] = v
    else:
        names, instances_ = apply_materials(meshes, qa)
    if mode == "rebuild":
        forward, sockets = mc.install_real_skeletal_mesh_sockets(meshes["Body"], {}, FBX / "sockets_ue5.json")
    else:
        forward, sockets = previous["forward"], previous["sockets"]
    require(max(item["readback_error_cm"] for item in sockets.values()) <= 0.05, "Socket readback")
    block = modular(qa)
    report = {
        "hero": "BruceLee",
        "engine": u.SystemLibrary.get_engine_version(),
        "forward": forward,
        "sockets": sockets,
        "native_bind_poses": native_bind_poses(qa) if mode == "rebuild" else previous["native_bind_poses"],
        "textures": names,
        "instances": instances_,
        "slots": {k: m["slots"] for k, m in qa["meshes"].items()},
        "protected_before": baseline,
        "blend_sha256": digest(WORK / "blend_qa_audit.json"),
    }
    (WORK / "modular.json").write_text(json.dumps(block, indent=2) + "\n", encoding="utf8")
    player = Player(block, forward)
    world, shots, groups = studio(player, report)
    u.SystemLibrary.execute_console_command(world, "Editor.AsyncAssetCompilationFinishAll")
    Capture(world, shots, STAGE, output, report, groups)


if __name__ == "__main__":
    run()
