"""Live 55-degree read-only S08Arena plate. Only the local contact-shadow material is saved."""

import hashlib
import math
from pathlib import Path
import subprocess
import sys
import traceback
import unreal as u

S = Path(__file__).resolve().parent
sys.path[:0] = [str(S), str(S.parents[3] / ".agents/skills/character-model-polish/scripts")]
import modular_common_ue5 as mcu
from lookdev import BASE, DATA
from ue_content import ROOT as UE_ROOT, load_assets, checked as _load, MODULES
from ue_studio import RAW, character, combat, PlateCapture

TAG = "HUNTSMAN_BOARD"
META_PATH = BASE / "work/marmoreal_board_audit.json"


def arena_path():
    folder = BASE.parents[2] / "unreal/Unmatched"
    requested = "/Game/S08/Maps/S08Arena"
    config = (folder / "Config/DefaultEngine.ini").read_text(encoding="utf-8-sig")
    configured = next(l.split("=", 1)[1].strip() for l in config.splitlines() if l.startswith("GameDefaultMap="))
    # Resolve the game's actual S08Arena package in checkouts where the Maps segment is absent.
    for pkg in (requested, configured):
        if pkg not in (requested, "/Game/S08/S08Arena"):
            continue
        path = folder / "Content" / (pkg.removeprefix("/Game/") + ".umap")
        if path.is_file():
            return pkg, path
    raise RuntimeError("S08Arena is missing")


def main():
    pkg, map_file = arena_path()
    digest = hashlib.sha256(map_file.read_bytes()).hexdigest()
    level_sub = u.get_editor_subsystem(u.LevelEditorSubsystem)
    if not level_sub.load_level(pkg):
        raise RuntimeError("Failed to load S08Arena")
    world = u.EditorLevelLibrary.get_editor_world()
    if world.get_path_name().split(".")[0] != pkg:
        raise RuntimeError(world.get_path_name())
    assets = load_assets()
    board_scale = DATA["budgetUU"] / assets[-1]["figureTopUU"]
    z_base = 0.0
    ped_sm = assets[1][MODULES["Pedestal"]]
    ped_s1 = assets[3]["classic"]["materials"]["Pedestal"]
    mi_ped_rim_s1 = ped_s1[0]
    plane_sm = _load("/Engine/BasicShapes/Plane.Plane")
    cube_sm = _load("/Engine/BasicShapes/Cube.Cube")
    mi_marm = _load("/Game/EnvMaps/Marmoreal/MI_Marmoreal_MapBoard")
    board_a = u.EditorLevelLibrary.spawn_actor_from_class(
        u.StaticMeshActor, u.Vector(0.0, 0.0, 0.0), u.Rotator(pitch=0.0, yaw=180.0, roll=0.0)
    )
    board_a.set_actor_label("Temp_Marmoreal_BoardPlane")
    board_a.static_mesh_component.set_static_mesh(plane_sm)
    board_a.set_actor_scale3d(u.Vector(8.91333, 5.77333, 1.0))
    board_a.static_mesh_component.set_material(0, mi_marm)

    tray_a = u.EditorLevelLibrary.spawn_actor_from_class(
        u.StaticMeshActor, u.Vector(0.0, 0.0, -50.4), u.Rotator(pitch=0.0, yaw=0.0, roll=0.0)
    )
    tray_a.set_actor_label("Temp_Marmoreal_Tray")
    tray_a.static_mesh_component.set_static_mesh(cube_sm)
    tray_a.set_actor_scale3d(u.Vector(9.6, 6.4, 1.0))
    tray_a.static_mesh_component.set_material(0, mi_ped_rim_s1)

    for a in list(u.EditorLevelLibrary.get_all_level_actors()):
        if isinstance(a, (u.DirectionalLight, u.SkyLight, u.PointLight, u.RectLight, u.PostProcessVolume)):
            a.set_actor_hidden_in_game(True)

    key = u.EditorLevelLibrary.spawn_actor_from_class(
        u.DirectionalLight, u.Vector(0, 0, 500), u.Rotator(pitch=-49.0, yaw=-118.0, roll=0.0)
    )
    key.light_component.set_editor_property("intensity", 5.3)
    key.light_component.set_editor_property("contact_shadow_length", 0.017)
    key.light_component.set_editor_property("shadow_bias", 0.32)
    key.light_component.set_editor_property("light_color", u.Color(r=255, g=246, b=234, a=255))
    key.light_component.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    key.light_component.set_editor_property("cast_shadows", True)

    fill_face = u.EditorLevelLibrary.spawn_actor_from_class(
        u.DirectionalLight, u.Vector(0, 0, 500), u.Rotator(pitch=-4.0, yaw=-88.0, roll=0.0)
    )
    fill_face.set_actor_label("Temp_CameraFaceFill")
    fill_face.light_component.set_editor_property("intensity", 7.6)
    fill_face.light_component.set_editor_property("light_color", u.Color(r=255, g=246, b=234, a=255))
    fill_face.light_component.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    fill_face.light_component.set_editor_property("cast_shadows", False)
    fill_face.light_component.set_editor_property("specular_scale", 0.24)

    hero_low_fill = u.EditorLevelLibrary.spawn_actor_from_class(
        u.DirectionalLight, u.Vector(0, 0, 500), u.Rotator(pitch=+16.0, yaw=-90.0, roll=0.0)
    )
    hero_low_fill.set_actor_label("Temp_HeroLowFaceFill")
    hero_low_fill.light_component.set_editor_property("intensity", 8.9)
    hero_low_fill.light_component.set_editor_property("light_color", u.Color(r=255, g=246, b=234, a=255))
    hero_low_fill.light_component.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    hero_low_fill.light_component.set_editor_property("cast_shadows", False)
    hero_low_fill.light_component.set_editor_property("specular_scale", 0.18)

    bounce_marble = u.EditorLevelLibrary.spawn_actor_from_class(
        u.DirectionalLight, u.Vector(0, 0, 500), u.Rotator(pitch=+24.0, yaw=-90.0, roll=0.0)
    )
    bounce_marble.set_actor_label("Temp_MarbleGroundBounce")
    bounce_marble.light_component.set_editor_property("intensity", 3.65)
    bounce_marble.light_component.set_editor_property("light_color", u.Color(r=255, g=242, b=226, a=255))
    bounce_marble.light_component.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    bounce_marble.light_component.set_editor_property("cast_shadows", False)
    bounce_marble.light_component.set_editor_property("specular_scale", 0.14)

    sky = u.EditorLevelLibrary.spawn_actor_from_class(
        u.SkyLight, u.Vector(0, 0, 400), u.Rotator(pitch=0.0, yaw=0.0, roll=0.0)
    )
    sky.light_component.set_editor_property("source_type", u.SkyLightSourceType.SLS_CAPTURED_SCENE)
    sky.light_component.set_editor_property("intensity", 1.84)
    sky.light_component.set_editor_property("real_time_capture", False)

    rim = u.EditorLevelLibrary.spawn_actor_from_class(
        u.DirectionalLight, u.Vector(0, 0, 500), u.Rotator(pitch=-18.0, yaw=82.0, roll=0.0)
    )
    rim.light_component.set_editor_property("intensity", 4.2)
    rim.light_component.set_editor_property("light_color", u.Color(r=232, g=242, b=255, a=255))
    rim.light_component.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    rim.light_component.set_editor_property("cast_shadows", False)

    ppv = u.EditorLevelLibrary.spawn_actor_from_class(
        u.PostProcessVolume, u.Vector(0, 0, 100), u.Rotator(pitch=0.0, yaw=0.0, roll=0.0)
    )
    ppv.set_editor_property("unbound", True)
    s = ppv.get_editor_property("settings")
    s.set_editor_property("override_auto_exposure_method", True)
    s.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_HISTOGRAM)
    s.set_editor_property("override_auto_exposure_min_brightness", True)
    s.set_editor_property("auto_exposure_min_brightness", 1.0)
    s.set_editor_property("override_auto_exposure_max_brightness", True)
    s.set_editor_property("auto_exposure_max_brightness", 1.0)
    s.set_editor_property("override_auto_exposure_bias", True)
    s.set_editor_property("auto_exposure_bias", 0.04)
    ppv.set_editor_property("settings", s)
    m_ao = mcu.begin_mat(
        f"{UE_ROOT}/Materials",
        "M_Board_ContactAO",
        two_sided=False,
        blend_mode=u.BlendMode.BLEND_TRANSLUCENT,
        shading_model=u.MaterialShadingModel.MSM_UNLIT,
    )
    g_ao = mcu.MatGraph(m_ao)
    uv_ao = g_ao.uv(0, -400, 0)
    c_ao = g_ao.custom(
        "RadialContactAO",
        u.CustomMaterialOutputType.CMOT_FLOAT1,
        ("UV",),
        "float d = length((UV - float2(0.5, 0.5)) * 2.0); float tight = 1.0 - smoothstep(0.64, 0.88, d); float soft = 1.0 - smoothstep(0.46, 1.0, d); return saturate(tight * 0.62 + soft * 0.38) * 0.96;",
        -160,
        0,
    )
    g_ao.conn(uv_ao, "", c_ao, "UV")
    g_ao.prop(
        g_ao.vector("ShadowCol", (0.008, 0.010, 0.014, 1.0), -160, -140),
        "RGB",
        u.MaterialProperty.MP_EMISSIVE_COLOR,
    )
    g_ao.prop(c_ao, "", u.MaterialProperty.MP_OPACITY)
    u.MaterialEditingLibrary.recompile_material(m_ao)
    mcu.save_asset(m_ao)

    def _spawn_board_unit(label, xy, yaw, key="classic", clip="Idle", frame=15):
        _, grp = character(assets, label, u.Vector(*xy, z_base), yaw, key, clip, frame, board_scale)
        ao_a = u.EditorLevelLibrary.spawn_actor_from_class(
            u.StaticMeshActor, u.Vector(xy[0] - 2.0, xy[1] + 2.5, 0.08), u.Rotator(pitch=0.0, yaw=0.0, roll=0.0)
        )
        ao_a.set_actor_label(f"{label}_ContactAO")
        ao_a.static_mesh_component.set_static_mesh(plane_sm)
        ao_a.static_mesh_component.set_material(0, m_ao)
        ao_a.static_mesh_component.set_cast_shadow(False)
        ao_sc = (0.505 * 2.0 * board_scale) * 1.32
        ao_a.set_actor_scale3d(u.Vector(ao_sc, ao_sc, 1.0))
        grp.append(ao_a)
        return grp

    def _spawn_neighbor_hero_ro(label, mesh_path, xy, yaw_deg, budget_uu=87.999):
        """Spawn a shipped neighboring Unmatched hero strictly READ-ONLY in memory atop a matching tabletop slate base for 100% scale & plinth parity."""
        sm = _load(mesh_path)
        ped_h_board = 21.0 * board_scale
        a_nped = u.EditorLevelLibrary.spawn_actor_from_class(
            u.StaticMeshActor, u.Vector(xy[0], xy[1], z_base), u.Rotator(pitch=0.0, yaw=yaw_deg, roll=0.0)
        )
        a_nped.set_actor_label(f"{label}_BasePlinth")
        a_nped.static_mesh_component.set_static_mesh(ped_sm)
        for i, mat in enumerate(ped_s1):
            a_nped.static_mesh_component.set_material(i, mat)
        a_nped.set_actor_scale3d(u.Vector(board_scale, board_scale, board_scale))

        bb = sm.get_bounding_box()
        h_uu = max(1.0, float(bb.max.z - bb.min.z))
        # Scale references include the height of their plinth in the board budget.
        sc = (budget_uu - ped_h_board) / h_uu
        z_off = ped_h_board - float(bb.min.z) * sc
        a = u.EditorLevelLibrary.spawn_actor_from_class(
            u.StaticMeshActor, u.Vector(xy[0], xy[1], z_off), u.Rotator(pitch=0.0, yaw=yaw_deg, roll=0.0)
        )
        a.set_actor_label(label)
        a.static_mesh_component.set_static_mesh(sm)
        a.set_actor_scale3d(u.Vector(sc, sc, sc))
        ao_n = u.EditorLevelLibrary.spawn_actor_from_class(
            u.StaticMeshActor, u.Vector(xy[0] - 2.0, xy[1] + 2.5, 0.08), u.Rotator(pitch=0.0, yaw=0.0, roll=0.0)
        )
        ao_n.set_actor_label(f"{label}_ContactAO")
        ao_n.static_mesh_component.set_static_mesh(plane_sm)
        ao_n.static_mesh_component.set_material(0, m_ao)
        ao_n.static_mesh_component.set_cast_shadow(False)
        ao_sc_n = (0.505 * 2.0 * board_scale) * 1.32
        ao_n.set_actor_scale3d(u.Vector(ao_sc_n, ao_sc_n, 1.0))
        mcu.log(
            TAG,
            f"Spawned read-only scale neighbor {label} on matching tabletop base: raw_h={h_uu:.2f}cm -> sc={sc:.4f} (total {budget_uu:.1f} UU!)",
        )
        return [a_nped, a, ao_n]

    g_n1 = _spawn_neighbor_hero_ro(
        "Neighbor_KingArthur_RO",
        "/Game/PipelineCandidates/KingArthur/HP2/king-arthur-h2-tripo-4f059621-tex8k-pbr-clean.king-arthur-h2-tripo-4f059621-tex8k-pbr-clean",
        (-112.0, 66.0),
        15.0,
        budget_uu=87.999,
    )

    # A local soft key gives the dark green trim separation from the green field.
    # It exists only for this unsaved capture and uses the board camera direction.
    caplight = u.EditorLevelLibrary.spawn_actor_from_class(
        u.RectLight,
        u.Vector(-86.0, 58.0, 119.0),
        u.MathLibrary.find_look_at_rotation(u.Vector(-86.0, 58.0, 119.0), u.Vector(-57.0, 18.0, 57.0)),
    )
    caplight.set_actor_label("Temp_HuntsmanBoardKey")
    lamp = caplight.light_component
    lamp.set_editor_property("intensity_units", u.LightUnits.CANDELAS)
    lamp.set_editor_property("source_width", 68.0)
    lamp.set_editor_property("source_height", 65.0)
    lamp.set_editor_property("attenuation_radius", 164.0)
    lamp.set_editor_property("cast_shadows", False)
    lamp.set_editor_property("intensity", 7.8)
    lamp.set_editor_property("light_color", u.Color(r=255, g=247, b=224, a=255))
    # The farther tile is in the shade cast by the board rim. A second
    # low-intensity soft key separates the narrow fur outline from the print.
    upper = u.Vector(42.0, -14.0, 116.0)
    rimlight = u.EditorLevelLibrary.spawn_actor_from_class(
        u.RectLight, upper, u.MathLibrary.find_look_at_rotation(upper, u.Vector(1.0, -39.0, 52.0))
    )
    rimlight.set_actor_label("Temp_Table_Bounce")
    for prop, val in [
        ("intensity_units", u.LightUnits.CANDELAS),
        ("source_width", 50.0),
        ("source_height", 40.0),
        ("attenuation_radius", 129.0),
        ("cast_shadows", False),
        ("intensity", 3.46),
        ("light_color", u.Color(r=230, g=241, b=255, a=255)),
    ]:
        rimlight.light_component.set_editor_property(prop, val)
    g1 = _spawn_board_unit("Classic", (-57.0, 18.0), 82.0)
    g2 = _spawn_board_unit("Contact", (4.0, -36.0), 135.0, "classic", "LungeAttack", 7)
    g2 += combat(g2, None, u.Vector(0, 0, 0), scale=board_scale, create=False)
    g3 = _spawn_board_unit("Winter", (4.0, 94.0), 94.0, "winter_wolf")
    g5 = _spawn_board_unit("Hearth", (64.0, 18.0), 97.0, "camp_hatless")
    g_n2 = _spawn_neighbor_hero_ro(
        "Neighbor_Medusa_RO",
        "/Game/PipelineCandidates/Medusa/HPLD/SM_Medusa_HP_Showcase.SM_Medusa_HP_Showcase",
        (118.0, 66.0),
        -18.0,
        budget_uu=87.999,
    )

    elevation = 55.0
    radius = 462.0
    angle = math.radians(elevation)
    target = (4.0, 34.0, 29.0)
    camera = (target[0], target[1] + radius * math.cos(angle), target[2] + radius * math.sin(angle))
    shots = [
        dict(
            name="06_marmoreal_board_55deg.png",
            res=(3840, 2160),
            loc=camera,
            tgt=target,
            fov=44.0,
            visible_groups=None,
        )
    ]
    audit = dict(
        hero="Huntsman",
        board="Marmoreal",
        board_scale=board_scale,
        board_height_uu=board_scale * assets[-1]["figureTopUU"],
        level=world.get_path_name(),
        map_sha256_before=digest,
        scale_neighbors_ro=["KingArthur", "Medusa"],
        elevation_deg=math.degrees(math.atan2(camera[2] - target[2], camera[1] - target[1])),
        camera=camera,
        target=target,
        saved_s08_arena=False,
    )

    class BoardShot(PlateCapture):
        def finish(self, ok=True):
            self.audit["map_sha256_after"] = hashlib.sha256(map_file.read_bytes()).hexdigest()
            if self.audit["map_sha256_after"] != digest:
                ok = False
            if ok:
                try:
                    subprocess.run(["python", str(BASE / "scripts/plates.py"), "board"], check=True)
                except Exception:
                    u.log_error(traceback.format_exc())
                    ok = False
            super().finish(ok)

    BoardShot(world, shots, RAW, META_PATH, audit, {"all": g_n1 + g1 + g2 + g3 + g5 + g_n2})


if __name__ == "__main__":
    main()
