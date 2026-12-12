"""Five UE SceneCapture plates from live, posed LeaderPose assemblies."""

import math
import random
import subprocess
import time
import traceback

import unreal as u
import modular_common_ue5 as mcu
from lookdev import BASE
from ue_content import LEVEL as UE_LEVEL, MT as UE_MATS, MODULES, SOCKET, checked

UE_MIS = UE_MATS + "/Skins"
EAL = u.EditorAssetLibrary
RAW = BASE / "scratch/live"
AUDIT_PATH = BASE / "work/ue5_import_audit.json"


def _apply_ped_mats(actors, ped_mats):
    if not actors or not ped_mats:
        return
    for a in actors:
        if a is not None and str(a.get_actor_label()).endswith("_Pedestal"):
            smc = a.static_mesh_component
            for idx, m in enumerate(ped_mats):
                if m is not None:
                    smc.set_material(idx, m)


def set_cpd_on_group(actors, hit_tint=0.0, dissolve=0.0, dissolve_style=0.0):
    for a in actors:
        if a is None:
            continue
        comps = []
        if hasattr(a, "skeletal_mesh_component") and a.skeletal_mesh_component is not None:
            comps.append(a.skeletal_mesh_component)
        if hasattr(a, "static_mesh_component") and a.static_mesh_component is not None:
            comps.append(a.static_mesh_component)
        for c in comps:
            c.set_custom_primitive_data_float(12, float(hit_tint))
            c.set_custom_primitive_data_float(13, float(dissolve))
            c.set_custom_primitive_data_float(14, float(dissolve_style))


def studio():
    level_sub = u.get_editor_subsystem(u.LevelEditorSubsystem)
    if EAL.does_asset_exist(UE_LEVEL):
        EAL.delete_asset(UE_LEVEL)
    level_sub.new_level(UE_LEVEL)
    world = u.EditorLevelLibrary.get_editor_world()
    if "L_HuntsmanModularShowcase" not in str(world.get_name()):
        raise RuntimeError(f"SAFETY ABORT: wrong world '{world.get_name()}'!")

    mcu.setup_clean_studio_v2(UE_MATS)

    studio_rim = u.EditorLevelLibrary.spawn_actor_from_class(
        u.DirectionalLight, u.Vector(-300, 0, 320), u.Rotator(pitch=-18.0, yaw=158.0, roll=0.0)
    )
    studio_rim.set_actor_label("Studio_CoolBackRim")
    studio_rim.light_component.set_editor_property("intensity", 1.75)
    studio_rim.light_component.set_editor_property("light_color", u.Color(r=224, g=236, b=255, a=255))
    studio_rim.light_component.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    studio_rim.light_component.set_editor_property("cast_shadows", False)

    # Neutral dark charcoal studio backdrop matching sheet-huntsman.png (#262626)
    mi_bg = mcu.make_mi(
        UE_MIS,
        "MI_Huntsman_StudioBackdrop",
        u.load_asset(f"{UE_MATS}/M_Studio_Backdrop"),
        vectors={"BgColor": (0.081, 0.081, 0.077, 1.0)},
        scalars={"Rough": 0.96, "Spec": 0.02},
    )
    mi_fl = mcu.make_mi(
        UE_MIS,
        "MI_Huntsman_StudioFloor",
        u.load_asset(f"{UE_MATS}/M_Studio_Backdrop"),
        vectors={"BgColor": (0.093, 0.091, 0.088, 1.0)},
        scalars={"Rough": 0.94, "Spec": 0.02},
    )
    for a in u.EditorLevelLibrary.get_all_level_actors():
        if a.get_actor_label() == "Studio_KeyLight":
            key = a.light_component
            key.set_editor_property("shadow_bias", 0.28)
            key.set_editor_property("contact_shadow_length", 0.009)
            key.set_editor_property("contact_shadow_casting_intensity", 0.45)
            key.set_editor_property("light_source_angle", 3.6)
        elif a.get_actor_label() == "Studio_Backdrop":
            a.set_actor_location(u.Vector(-520, 0, 300), False, False)
            a.set_actor_scale3d(u.Vector(0.5, 160.0, 36.0))
            a.static_mesh_component.set_material(0, mi_bg)
        elif a.get_actor_label() == "Studio_Floor":
            # Top of the half-height floor cube coincides with the base plane.
            a.set_actor_location(u.Vector(0, 0, -25.0), False, False)
            a.set_actor_scale3d(u.Vector(40.0, 160.0, 0.5))
            a.static_mesh_component.set_material(0, mi_fl)
    for elbl, eloc, etgt, einten, ecol, esz in (
        # The portrait key and the compact corneal softbox are independent.
        (
            "Studio_FaceBounce",
            u.Vector(158, -158, 264),
            u.Vector(0, 0, 174),
            23.5,
            u.Color(r=255, g=242, b=224, a=255),
            70.0,
        ),
        (
            "Studio_EyeCatchlight",
            u.Vector(142, -37, 211),
            u.Vector(0, 0, 190),
            9.4,
            u.Color(r=255, g=250, b=240, a=255),
            8.5,
        ),
        (
            "Studio_LeftEdgeKey",
            u.Vector(285, 522, 198),
            u.Vector(0, 481, 108),
            66.0,
            u.Color(r=255, g=246, b=236, a=255),
            320.0,
        ),
        (
            "Studio_RightEdgeKey",
            u.Vector(295, -522, 195),
            u.Vector(0, -481, 114),
            65.0,
            u.Color(r=255, g=246, b=236, a=255),
            320.0,
        ),
        (
            "Studio_TurnFill",
            u.Vector(192, 240, 157),
            u.Vector(0, 178, 114),
            19.4,
            u.Color(r=247, g=246, b=244, a=255),
            160.0,
        ),
        (
            "Studio_BootBounce",
            u.Vector(255, 0, 44),
            u.Vector(0, 0, 79),
            8.4,
            u.Color(r=216, g=228, b=246, a=255),
            287.0,
        ),
        (
            "Studio_StripFloorFill",
            u.Vector(1480, 0, 380),
            u.Vector(0, 0, 40),
            180.0,
            u.Color(r=246, g=248, b=255, a=255),
            1400.0,
        ),
        (
            "Studio_OverheadFloor",
            u.Vector(720, 0, 560),
            u.Vector(720, 0, 0),
            240.0,
            u.Color(r=240, g=244, b=252, a=255),
            1800.0,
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
        # Wide fill panels must not reflect across the whole eye.
        if elbl in (
            "Studio_TurnFill",
            "Studio_BootBounce",
            "Studio_LeftEdgeKey",
            "Studio_RightEdgeKey",
            "Studio_StripFloorFill",
            "Studio_OverheadFloor",
        ):
            rl.light_component.set_editor_property("specular_scale", 0.14)

    return level_sub, world


def character(assets, label, position, yaw=0, key="classic", take="Idle", frame=15, scale=1.0):
    sk, sm, clips, skins, doc = assets
    config = skins[key]
    rot = u.Rotator(pitch=0.0, yaw=float(yaw - doc["forward_yaw"]), roll=0.0)
    smc, group = mcu.spawn_modular_character(
        label,
        position,
        rot,
        sk["Body"],
        {k: v for k, v in sk.items() if k != "Body"},
        sm,
        config,
        clips[take],
        frame / 24.0,
        sm[MODULES["Pedestal"]],
        config["materials"]["Pedestal"][0],
    )
    _apply_ped_mats(group, config["materials"]["Pedestal"])
    if scale != 1.0:
        v = u.Vector(scale, scale, scale)
        group[0].set_actor_scale3d(v)
        group[-1].set_actor_scale3d(v)
    if len(group) != len(sk) - len(config["hidden_parts"]) + 2:
        raise RuntimeError(f"Wrong wardrobe count {label}")
    return smc, group


def emissive(label, rgb):
    mat = mcu.begin_mat(
        UE_MATS,
        "M_Huntsman_" + label,
        two_sided=True,
        blend_mode=u.BlendMode.BLEND_OPAQUE,
        shading_model=u.MaterialShadingModel.MSM_UNLIT,
    )
    g = mcu.MatGraph(mat)
    g.prop(g.vector("Flare", (*rgb, 1.0), -190, 0), "RGB", u.MaterialProperty.MP_EMISSIVE_COLOR)
    u.MaterialEditingLibrary.recompile_material(mat)
    mcu.save_asset(mat)
    return mat


def combat(impact, ash, offset, scale=1.0, create=False):
    """Swept ember arcs, angular chips of light and falling cinders in world space."""
    rng = random.Random(177)
    tags = {
        "Flint": (21.0, 6.9, 1.2),
        "Copper": (5.4, 0.68, 0.085),
        "Ash": (0.024, 0.019, 0.017),
        "Ice": (4.3, 10.7, 15.4),
    }
    materials = {k: emissive(k, v) if create else checked(f"{UE_MATS}/M_Huntsman_{k}") for k, v in tags.items()}
    spark = checked("/Engine/BasicShapes/Sphere")
    cube = checked("/Engine/BasicShapes/Cube")
    new = []

    def fleck(p, axis, l, r, mat, chip=False):
        actor = u.EditorLevelLibrary.spawn_actor_from_class(
            u.StaticMeshActor, p, u.MathLibrary.find_look_at_rotation(p, p + axis)
        )
        actor.set_actor_label("Huntsman_" + mat + "_" + str(len(new)))
        comp = actor.static_mesh_component
        comp.set_mobility(u.ComponentMobility.MOVABLE)
        comp.set_static_mesh(cube if chip else spark)
        comp.set_material(0, materials[mat])
        comp.set_cast_shadow(False)
        comp.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        actor.set_actor_scale3d(u.Vector(l, r, r * (0.68 if chip else 1.0)) * float(scale / 100.0))
        new.append(actor)

    # The contact marker moves with the actual registered socket.
    actor = next(a for a in impact if a.get_actor_label().endswith("_Axe"))
    xf = actor.get_actor_transform()
    box = actor.static_mesh_component.get_editor_property("static_mesh").get_bounding_box()
    l = box.min
    h = box.max
    if h.y - l.y > h.x - l.x:
        tip = u.Vector(0, (h.y if abs(h.y) > abs(l.y) else l.y) * 0.805, 39.0)
    else:
        tip = u.Vector((h.x if abs(h.x) > abs(l.x) else l.x) * 0.805, 0, 39.0)
    centre = u.MathLibrary.transform_location(xf, tip)
    for strand in range(5):
        # Trails follow a curved release path, with the tips falling behind the moving prop.
        a = centre + u.Vector(-strand, 1.6 * strand, 1.9 * strand) * scale
        for j in range(16):
            f = (j + 1) / 16.0
            b = (
                centre
                + u.Vector(
                    -strand - f * (26.0 + 4 * strand),
                    1.6 * strand - f * (37.0 + 8 * strand),
                    1.9 * strand + 73 * f - 28 * f * f + 8 * math.sin(f * math.pi),
                )
                * scale
            )
            fleck(
                (a + b) * 0.5,
                b - a,
                (b - a).length() * 1.34 / scale,
                (0.56 if strand else 1.45) * (1.08 - f),
                "Ice" if strand == 0 else "Flint",
            )
            a = b
    for j in range(71):
        angle = rng.uniform(0, math.tau)
        d = u.Vector(rng.uniform(-0.9, 0.9), math.cos(angle), math.sin(angle)).normal()
        length = rng.uniform(3.0, 31.0)
        fleck(
            centre + d * (length * scale),
            d,
            rng.uniform(1.1, 9.8),
            rng.uniform(0.23, 0.77),
            "Flint" if j % 5 else "Copper",
            j % 3 == 0,
        )
    glow = u.EditorLevelLibrary.spawn_actor_from_class(
        u.PointLight, centre + u.Vector(19, -4, 5) * scale, u.Rotator()
    )
    glow.light_component.set_editor_property("intensity", 9.0 * scale**2)
    glow.light_component.set_editor_property("attenuation_radius", 58.0 * scale)
    glow.light_component.set_editor_property("light_color", u.Color(r=255, g=194, b=127, a=255))
    glow.light_component.set_editor_property("cast_shadows", False)
    new.append(glow)
    if ash is not None:
        for j in range(146):
            a = rng.uniform(-math.pi, math.pi)
            high = j < 103
            height = rng.uniform(23, 108) if high else rng.uniform(21.25, 21.65)
            r = rng.uniform(12, 46)
            p = offset + u.Vector(r * math.sin(a), r * math.cos(a), height) * scale
            v = u.Vector(rng.uniform(-0.45, 0.45), rng.uniform(-0.35, 0.35), 1 if high else 0.07)
            fleck(
                p,
                v,
                rng.uniform(0.42, 3.45),
                rng.uniform(0.19, 0.94),
                ("Flint", "Copper", "Copper", "Ash")[j % 4],
                True,
            )
        for y in (-17, 19):
            loc = offset + u.Vector(0, y, 32) * scale
            light = u.EditorLevelLibrary.spawn_actor_from_class(u.PointLight, loc, u.Rotator())
            light.light_component.set_editor_property("intensity", 2.8 * scale**2)
            light.light_component.set_editor_property("attenuation_radius", 56.0 * scale)
            light.light_component.set_editor_property("light_color", u.Color(r=255, g=84, b=21, a=255))
            light.light_component.set_editor_property("cast_shadows", False)
            new.append(light)
    return new


class PlateCapture(mcu.UE5ShowcaseCaptureV2):
    """Use the RHI allocation API. The editor property widget clamps each axis to 2048."""

    def tick(self, dt):
        if self.state == "warmup" and self.frame >= 89:
            self.state = "setup_shot"
        if self.state != "setup_shot" or self.shot_idx >= len(self.shots):
            return super().tick(dt)
        try:
            self.frame += 1
            shot = self.shots[self.shot_idx]
            self._apply_visibility(shot.get("visible_groups"))
            pps = self.cap.get_editor_property("post_process_settings")
            for setting, value in [
                ("ambient_occlusion_intensity", 0.44),
                ("ambient_occlusion_power", 1.33),
                ("ambient_occlusion_bias", 0.42),
                ("ambient_occlusion_quality", 93.0),
                ("ambient_occlusion_radius", 6.0),
                ("ambient_occlusion_radius_in_ws", True),
            ]:
                pps.set_editor_property("override_" + setting, True)
                pps.set_editor_property(setting, value)
            self.cap.set_editor_property("post_process_settings", pps)
            w, h = shot["res"]
            self.rt = u.RenderingLibrary.create_render_target2d(
                self.world, w, h, u.TextureRenderTargetFormat.RTF_RGBA8
            )
            self.cap.set_editor_property("texture_target", self.rt)
            actual = [self.rt.get_editor_property(k) for k in ("size_x", "size_y")]
            if actual != [w, h]:
                raise RuntimeError(f"Wrong render target: {actual}")
            loc = u.Vector(*shot["loc"])
            tgt = u.Vector(*shot["tgt"])
            self.cam_actor.set_actor_location_and_rotation(
                loc, u.MathLibrary.find_look_at_rotation(loc, tgt), False, False
            )
            self.cap.set_editor_property("fov_angle", float(shot["fov"]))
            self.cap.capture_scene()
            self.wait_until = self.frame + 16
            self.state = "warmup_cap"
        except Exception:
            u.log_error(traceback.format_exc())
            self.finish(ok=False)


def capture(assets, start):
    editor, world = studio()
    doc = assets[-1]
    group = {}

    def add(g, label, y=0.0, yaw=0.0, skin="classic", clip="Idle", frame=15):
        body, parts = character(assets, label, u.Vector(0, y, 0), yaw, skin, clip, frame)
        group.setdefault(g, []).extend(parts)
        return body, parts

    # Save only the composed showroom. Capture-only groups never enter the saved map.
    for name, y, yaw in [("Front", 177, -4), ("Right", 59, 88), ("Rear", -59, 182), ("ThreeQuarter", -182, -41)]:
        add("turn", "Huntsman_" + name, y, yaw)
    if not editor.save_current_level():
        raise RuntimeError("Failed to save showcase level")
    a, _ = add("face", "Portrait")
    b, _ = add("angle", "Brow", 0, -36, "camp_hatless")
    c, _ = add("detail", "Details", 0, 16)
    d, _ = add("hand", "Palm", 0, 34)
    for i, (key, yaw, frame) in enumerate(
        [
            ("Idle", 0, 15),
            ("WalkCycle", -101, 6),
            ("LungeAttack", 54, 7),
            ("HitReact", -27, 5),
            ("DefenseBlock", -17, 11),
            ("DeathSettle", 54, 30),
            ("Victory", -3, 18),
        ]
    ):
        add("motion", "Pose_" + key, [480, 330, 123, -40, -182, -348, -506][i], yaw, "classic", key, frame)
    for i, name in enumerate(("classic", "winter_wolf", "camp_hatless")):
        add(name, "Skin_" + name, 61, -4.0, name)
        add(name + "_back", "Back_" + name, -61, 184.0, name)
    _, swing = add("effects", "Velocity", 119, 62, "classic", "LungeAttack", 7)
    _, hit = add("effects", "Crimson", -16, 6, "classic", "HitReact", 5)
    _, ash = add("effects", "Cinder", -187, -13)
    set_cpd_on_group(hit, 0.83, 0.0, 0.0)
    set_cpd_on_group(ash, 0.0, 0.33, 1.0)
    group["effects"] += combat(swing, ash, u.Vector(0, -187, 0), create=True)
    eye = a.get_socket_location(u.Name("head"))
    brow = b.get_socket_location(u.Name("head"))
    grip = d.get_socket_location(u.Name(SOCKET))
    gear = c.get_socket_location(u.Name(SOCKET))
    # Draw all plates at double linear resolution for subpixel hair and stitched edges.
    shots = []

    def shot(group_name, label, size, target, span, distance, up):
        fov = math.degrees(2.0 * math.atan(0.5 * span / distance))
        cam = (target[0] + distance, target[1], target[2] + up)
        shots.append(
            dict(
                name=label + ".png",
                res=tuple(v * 2 for v in size),
                loc=cam,
                tgt=target,
                fov=fov,
                visible_groups=({group_name} if isinstance(group_name, str) else set(group_name)),
            )
        )

    shot("turn", "01_turnaround_4views", (1920, 1080), (0, 0, 107), 551, 1620, 57)
    shot("face", "02_front", (960, 960), (eye.x + 5, eye.y, eye.z + 1), 60, 148, 3)
    shot("angle", "02_three_quarter", (960, 960), (brow.x + 6, brow.y + 2, brow.z + 2), 44, 113, 3)
    shot("hand", "02_hand", (960, 960), (grip.x, grip.y, grip.z), 28, 81, 40)
    shot("detail", "02_gear", (960, 960), (gear.x, gear.y + 11, gear.z + 32), 53, 141, 6)
    shot("motion", "03_animations_strip", (2048, 620), (0, 0, 121), 1162, 2187, 53)
    for name in ("classic", "winter_wolf", "camp_hatless"):
        shot((name, name + "_back"), "04_" + name + "_pair", (636, 568), (0, 0, 106), 307, 941, 24)
        shot(name, "04_" + name + "_bust", (636, 508), (0, 67, 156), 164, 361, 7)
    shot("effects", "05_combat_vfx_hittint_dissolve", (1920, 1080), (0, 0, 111), 587, 1030, 34)
    audit = dict(
        hero="Huntsman",
        asset_id=doc["assetId"],
        ue_root=doc["ueRoot"],
        fwd_yaw=doc["forward_yaw"],
        sockets=doc["sockets"],
        max_socket_readback_error_cm=doc["sockets"][SOCKET]["readback_error_cm"],
        contact_notifies=doc["contact"],
        texture_count=len(doc["textures"]),
        engine=u.SystemLibrary.get_engine_version(),
        elapsed_s=round(time.monotonic() - start, 2),
        poses={"contact_frame": 7, "idle_frame": 15},
        capture_groups={k: len(v) for k, v in group.items()},
    )

    class StudioShots(PlateCapture):
        def finish(self, ok=True):
            if ok:
                try:
                    subprocess.run(["python", str(BASE / "scripts/plates.py")], check=True)
                except Exception:
                    ok = False
                    u.log_error(traceback.format_exc())
            super().finish(ok)

    StudioShots(world, shots, RAW, AUDIT_PATH, audit, group)
