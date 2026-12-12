"""UE 5.9 studio and CPD tests for Little Red. Never save the startup level."""

import json
import hashlib
import sys
import os
from pathlib import Path
import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import red_ue as red
from red_output import write_text
from red_ue import (
    UE_LEVEL,
    UE_MATS,
    UE_MIS,
    UE_ROOT,
    EXP_ROOT,
    FBX_DIR,
    AUDIT_PATH,
    EAL,
    mcu,
)
from red_design import MESH, SPEC


def studio():
    level_sub = u.get_editor_subsystem(u.LevelEditorSubsystem)
    if EAL.does_asset_exist(UE_LEVEL):
        EAL.delete_asset(UE_LEVEL)
    level_sub.new_level(UE_LEVEL)
    world = u.EditorLevelLibrary.get_editor_world()
    if "L_LittleRedModularShowcase" not in str(world.get_name()):
        raise RuntimeError(f"SAFETY ABORT: wrong world '{world.get_name()}'!")

    mcu.setup_clean_studio_v2(UE_MATS)

    studio_rim = u.EditorLevelLibrary.spawn_actor_from_class(
        u.DirectionalLight, u.Vector(-300, 0, 320), u.Rotator(pitch=-18.0, yaw=158.0, roll=0.0)
    )
    studio_rim.set_actor_label("Studio_CoolBackRim")
    studio_rim.light_component.set_editor_property("intensity", 2.12)
    studio_rim.light_component.set_editor_property("light_color", u.Color(r=224, g=236, b=255, a=255))
    studio_rim.light_component.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    studio_rim.light_component.set_editor_property("cast_shadows", False)

    mi_bg = mcu.make_mi(
        UE_MIS,
        "MI_LittleRed_StudioBackdrop",
        u.load_asset(f"{UE_MATS}/M_Studio_Backdrop"),
        vectors={"BgColor": (0.105, 0.108, 0.114, 1.0)},
        scalars={"Rough": 0.96, "Spec": 0.02},
    )
    mi_fl = mcu.make_mi(
        UE_MIS,
        "MI_LittleRed_StudioFloor",
        u.load_asset(f"{UE_MATS}/M_Studio_Backdrop"),
        vectors={"BgColor": (0.125, 0.130, 0.138, 1.0)},
        scalars={"Rough": 0.94, "Spec": 0.02},
    )
    for a in u.EditorLevelLibrary.get_all_level_actors():
        if a.get_actor_label() == "Studio_KeyLight":
            a.light_component.set_editor_property("intensity", 5.40)
            a.light_component.set_editor_property("light_source_angle", 5.5)
            a.light_component.set_editor_property("contact_shadow_length", 0.014)
            a.light_component.set_editor_property("shadow_bias", 0.36)
        if a.get_actor_label() == "Studio_PostProcess":
            settings = a.get_editor_property("settings")
            settings.set_editor_property("auto_exposure_bias", -0.62)
            a.set_editor_property("settings", settings)
        if isinstance(a, u.RectLight):
            lc = a.light_component
            if a.get_actor_label() not in {"Studio_RimL", "Studio_RimR", "Studio_BackdropWash"}:
                lc.set_editor_property("intensity", 0.67 * lc.get_editor_property("intensity"))
        if a.get_actor_label() == "Studio_Backdrop":
            a.set_actor_location(u.Vector(-520, 0, 300), False, False)
            a.set_actor_scale3d(u.Vector(0.5, 160.0, 36.0))
            a.static_mesh_component.set_material(0, mi_bg)
        elif a.get_actor_label() == "Studio_Floor":
            a.set_actor_location(u.Vector(0, 0, -25.0), False, False)
            a.set_actor_scale3d(u.Vector(40.0, 160.0, 0.5))
            a.static_mesh_component.set_material(0, mi_fl)
    for elbl, eloc, etgt, einten, ecol, esz in (
        (
            "Studio_FaceBounce",
            u.Vector(175, -175, 225),
            u.Vector(0, 0, 174),
            11.4,
            u.Color(r=255, g=242, b=224, a=255),
            70.0,
        ),
        (
            "Studio_EyeCatchlight",
            u.Vector(142, -22, 186),
            u.Vector(0, 0, 178),
            2.2,
            u.Color(r=255, g=252, b=248, a=255),
            3.5,
        ),
        (
            "Studio_LeftEdgeKey",
            u.Vector(340, 570, 235),
            u.Vector(0, 540, 115),
            20.0,
            u.Color(r=255, g=246, b=236, a=255),
            320.0,
        ),
        (
            "Studio_RightEdgeKey",
            u.Vector(340, -570, 235),
            u.Vector(0, -540, 115),
            21.0,
            u.Color(r=255, g=246, b=236, a=255),
            320.0,
        ),
        (
            "Studio_StripFloorFill",
            u.Vector(1480, 0, 380),
            u.Vector(0, 0, 40),
            83.0,
            u.Color(r=246, g=248, b=255, a=255),
            1400.0,
        ),
        (
            "Studio_OverheadFloor",
            u.Vector(720, 0, 560),
            u.Vector(720, 0, 0),
            133.0,
            u.Color(r=240, g=244, b=252, a=255),
            1800.0,
        ),
        (
            "Studio_LowFill",
            u.Vector(184, 0, 29),
            u.Vector(0, 0, 31),
            17.5,
            u.Color(r=244, g=234, b=220, a=255),
            285.0,
        ),
        (
            "Studio_LowFillLeft",
            u.Vector(169, 354, 28),
            u.Vector(0, 337, 38),
            14.4,
            u.Color(r=244, g=234, b=220, a=255),
            288.0,
        ),
        (
            "Studio_LowFillRight",
            u.Vector(169, -354, 28),
            u.Vector(0, -337, 38),
            14.4,
            u.Color(r=244, g=234, b=220, a=255),
            288.0,
        ),
        (
            "Studio_RimFarL",
            u.Vector(-240, 600, 250),
            u.Vector(0, 570, 140),
            42.0,
            u.Color(r=225, g=238, b=255, a=255),
            240.0,
        ),
        (
            "Studio_RimFarR",
            u.Vector(-240, -600, 250),
            u.Vector(0, -570, 140),
            42.0,
            u.Color(r=225, g=238, b=255, a=255),
            240.0,
        ),
    ):
        rl = u.EditorLevelLibrary.spawn_actor_from_class(
            u.RectLight, eloc, u.MathLibrary.find_look_at_rotation(eloc, etgt)
        )
        rl.set_actor_label(elbl)
        rl.light_component.set_editor_property("intensity_units", u.LightUnits.CANDELAS)
        rl.light_component.set_editor_property("intensity", einten)
        rl.light_component.set_editor_property("light_color", ecol)
        rl.light_component.set_editor_property("source_width", esz)
        rl.light_component.set_editor_property("source_height", esz)
        rl.light_component.set_editor_property("attenuation_radius", 2400.0)
        rl.light_component.set_editor_property("cast_shadows", False)
        if elbl in (
            "Studio_LeftEdgeKey",
            "Studio_RightEdgeKey",
            "Studio_StripFloorFill",
            "Studio_OverheadFloor",
        ):
            rl.light_component.set_editor_property("specular_scale", 0.14)

    return world, level_sub


def emitter(name, color, ribbon=False):
    m = mcu.begin_mat(
        UE_MATS,
        name,
        two_sided=True,
        blend_mode=u.BlendMode.BLEND_ADDITIVE if ribbon else u.BlendMode.BLEND_OPAQUE,
        shading_model=u.MaterialShadingModel.MSM_UNLIT,
        skel=False,
    )
    g = mcu.MatGraph(m)
    v = g.vector("Color", (*color, 1.0), 32, 32)
    if ribbon:
        uv = g.uv(0, -500, 170)
        ramp = g.custom(
            "FadingArc",
            u.CustomMaterialOutputType.CMOT_FLOAT1,
            ("UV",),
            """
             if (UV.x < 0.99) return 1.0;
             float t = saturate(UV.x - 1.0);
             float ri= abs(UV.y-0.64);
             float core=exp(-ri*ri*120.0);
             float haze=(1.0-smoothstep(.12,.62,ri))*.24;
             float run=sin(t*3.14159);
             float taper=smoothstep(.018,.72,run)*(.42+.57*t);
             float filament=.84+.16*cos(47.0*UV.y+3.6*sin(8.0*t));
             return saturate((haze+core)*filament*taper);
             """,
            -210,
            170,
        )
        g.conn(uv, "", ramp, "UV")
        g.prop(ramp, "", u.MaterialProperty.MP_OPACITY)
    g.prop(v, "RGB", u.MaterialProperty.MP_EMISSIVE_COLOR)
    u.MaterialEditingLibrary.recompile_material(m)
    mcu.save_asset(m)
    return m


def import_or_open():
    fit = json.loads((EXP_ROOT / "work/blend_qa_audit.json").read_text())
    if fit["status"] != "PASS":
        raise RuntimeError("Rebuild the master first")
    revision = hashlib.sha256((EXP_ROOT / "work/blend_qa_audit.json").read_bytes()).hexdigest()
    if os.environ.get("LITTLERED_CAPTURE_ONLY") == "1":
        info = json.loads(AUDIT_PATH.read_text())
        if (
            info.get("hero") != "LittleRed"
            or info.get("status") not in ("OK", "IMPORTED")
            or info.get("blend_sha256") != revision
        ):
            raise RuntimeError("No successful import")
        info.pop("renders", None)
        return red.load_assets(), info
    from red_soundwave import import_sounds

    audio = import_sounds()
    tex = red.import_all_textures()
    sk, sm, anims = red.import_assets()
    yaw, report = mcu.install_real_skeletal_mesh_sockets(
        sk["Body"], sm, FBX_DIR / "sockets_ue5.json", compass_prop_name=MESH["Axe"], compass_expect="wide_x"
    )
    err = max(x["readback_error_cm"] for x in report.values())
    if set(report) != {v["socket"] for v in SPEC["sockets"].values()} or err > 0.05:
        raise ValueError(report)
    pbr, skin, hair = red.build_red_pbr_master(UE_MATS, tex)
    skins = red.build_skins(pbr, skin, hair, tex)
    for key, n in MESH.items():
        obj = sk[key] if key in sk else sm[n]
        mcu.bind_base_mesh_materials(obj, skins[0]["materials"][key])
    notify = mcu.attach_s08_contact_notify(anims["LungeAttack"], frame=7, fps=24.0)
    if len(notify) != 1:
        raise RuntimeError("Required US08ContactAnimNotify was not installed")
    info = {
        "hero": "LittleRed",
        "asset_id": SPEC["asset_id"],
        "blend_sha256": revision,
        "status": "IMPORTED",
        "ue_root": UE_ROOT,
        "engine": u.SystemLibrary.get_engine_version(),
        "fwd_yaw": yaw,
        "sockets": report,
        "max_socket_readback_error_cm": err,
        "contact_notifies": notify,
        "textures": len(tex),
        "audio": audio,
        "skeletal_meshes": len(sk),
        "static_meshes": len(sm),
        "sequences": {k: round(a.get_play_length(), 6) for k, a in anims.items()},
    }
    write_text(AUDIT_PATH, json.dumps(info, indent=2) + "\n", encoding="utf-8")
    return (sk, sm, anims, skins), info


def main():
    import subprocess
    import time

    start = time.monotonic()
    ver = u.SystemLibrary.get_engine_version()
    if not ver.startswith("5.9."):
        raise RuntimeError(ver)
    assets, info = import_or_open()
    micro = red.require(red.UE_TEX_BAKED + "/T_LittleRed_Micro_Normal_DX")
    size = [micro.blueprint_get_size_x(), micro.blueprint_get_size_y()]
    if size != [4096, 4096]:
        raise RuntimeError(f"Expected 4K UHM detail, found {size}")
    info["dermal_detail"] = json.loads((EXP_ROOT / "work/dermal_detail.json").read_text())
    info["dermal_detail"]["ue_resolution"] = size
    world, level = studio()
    groups = {}

    def place(group, name, y, angle=0, skin=0, clip="Idle", frame=15):
        comp, actors = red.spawn(assets, name, u.Vector(0, y, 0), angle, skin, clip, frame)
        groups.setdefault(group, []).extend(actors)
        return comp, actors

    for i, yaw in enumerate((0, -90, 180, -42)):
        place("turn", "Turn_" + str(i), 205.5 - i * 137, yaw)
    # Only the four views belong to the persistent showcase. Other shots are transient.
    if world.get_name() != "L_LittleRedModularShowcase" or not level.save_current_level():
        raise RuntimeError("Failed to save isolated showcase")
    face, _ = place("face", "Face", 0, frame=0)
    three, _ = place("three", "Portrait", 0, -30, 2, frame=0)
    hand, _ = place("hands", "Hands", 0, 3)
    anims = [
        ("Idle", 15, 0),
        ("WalkCycle", 7, -51),
        ("LungeAttack", 7, 49),
        ("HitReact", 7, 22),
        ("DefenseBlock", 12, -27),
        ("DeathSettle", 32, 39),
        ("Victory", 33, -12),
    ]
    for j, (clip, frame, yaw) in enumerate(anims):
        place("clips", "Clip_" + clip, (455, 316, 121, -17, -140, -311, -454)[j], yaw, 0, clip, frame)
    for j in range(6):
        place("skins", "Wardrobe_" + str(j), 331.25 - 132.5 * j, 180 if j % 2 else -3, j // 2)
    strike, _ = place("fx", "Contact", 114, 25, 0, "LungeAttack", 7)
    _, pulse = place("fx", "HitTint", -20)
    _, burn = place("fx", "Dissolve", -164, 8)
    red.set_cpd_on_group(pulse, hit_tint=1.0)
    red.set_cpd_on_group(burn, dissolve=0.30, dissolve_style=1.0)
    fire = emitter("M_LittleRed_Cinders", (9.2, 1.42, 0.092))
    ember = emitter("M_LittleRed_Ember", (3.74, 0.307, 0.043))
    ash = emitter("M_LittleRed_Ash", (0.38, 0.178, 0.090))
    carbon = emitter("M_LittleRed_Carbon", (0.126, 0.111, 0.103))
    white = emitter("M_LittleRed_Flash", (9.8, 3.9, 0.84), True)
    streak = emitter("M_LittleRed_Arc", (6.6, 0.82, 0.15), True)

    def effect(name, loc, rot, mats):
        obj = u.EditorLevelLibrary.spawn_actor_from_class(u.StaticMeshActor, loc, rot)
        obj.set_actor_label(name)
        c = obj.static_mesh_component
        c.set_mobility(u.ComponentMobility.MOVABLE)
        c.set_static_mesh(assets[1]["SM_LittleRed_" + name])
        c.set_cast_shadow(False)
        c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        for idx, mat in enumerate(mats):
            c.set_material(idx, mat)
        mcu.bind_base_mesh_materials(assets[1]["SM_LittleRed_" + name], mats)
        groups["fx"].append(obj)

    at = strike.get_socket_transform(u.Name("Socket_HandR_Axe"), u.RelativeTransformSpace.RTS_WORLD)
    center = at.translation + u.MathLibrary.transform_direction(at, u.Vector(0, 0, 21))
    effect("Slash", center + u.Vector(-9, 4, 1), u.Rotator(pitch=0.0, yaw=7.0, roll=-43.0), [white, streak])
    effect("AshEmbers", u.Vector(0, -164, 0), u.Rotator(0, 0, 0), [fire, ember, ash, carbon])
    shots = []

    def shot(name, group, loc, tgt, fov, res=(1920, 1080)):
        shots.append(dict(name=name, res=res, loc=loc, tgt=tgt, fov=fov, visible_groups={group}))

    def macro(key, group, p, dx, dy, dz, aim, fov):
        shot(
            "_q02_" + key + ".png",
            group,
            (p.x + dx, p.y + dy, p.z + dz),
            (p.x, p.y, p.z + aim),
            fov,
            (960, 960),
        )

    def eyes(comp):
        return (comp.get_socket_location("eye_l") + comp.get_socket_location("eye_r")) * 0.5

    shot("01_turnaround_4views.png", "turn", (1350, 0, 130), (0, 0, 97), 23.4)
    macro("front", "face", eyes(face), 106, 0, 3, -6, 25)
    macro("three", "three", eyes(three), 100, 0, 4, -3, 22.2)
    macro("axe", "hands", hand.get_socket_location("Socket_HandR_Axe"), 104, 0, 18, 1, 15.1)
    macro("basket", "hands", hand.get_socket_location("Socket_HandL_Basket"), 107, -25, 12, -8, 20)
    shot("03_animations_strip.png", "clips", (2010, 0, 142), (0, 0, 105), 30.0, (2048, 620))
    shot("04_skins_strip.png", "skins", (1650, 0, 139), (0, 0, 99), 27.5)
    shot("05_combat_vfx_hittint_dissolve.png", "fx", (1090, 8, 120), (0, 8, 98), 28.6)
    info.update(
        ssaa=2,
        clip_frames={x[0]: x[1] for x in anims},
        elapsed_s=round(time.monotonic() - start, 2),
        hit_tint_cpd=12,
        dissolve_cpd=[13, 14],
        fx_mesh="SM_LittleRed_Slash",
    )

    class Capture(red.Capture):
        def finish(self, ok=True):
            if ok:
                try:
                    proc = subprocess.run(
                        ["python", str(EXP_ROOT / "scripts/red_panels.py"), "quad", str(self.render_dir)],
                        capture_output=True,
                        creationflags=subprocess.CREATE_NO_WINDOW,
                    )
                    if proc.returncode:
                        raise RuntimeError(proc.stderr.decode("utf-8", errors="replace"))
                except Exception as exc:
                    u.log_error(str(exc))
                    ok = False
            super().finish(ok=ok)

    Capture(world, shots, red.UE_RENDER_DIR, AUDIT_PATH, info, groups)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback

        u.log_error(traceback.format_exc())
        u.SystemLibrary.execute_console_command(u.EditorLevelLibrary.get_editor_world(), "QUIT_EDITOR")
        sys.exit(1)
