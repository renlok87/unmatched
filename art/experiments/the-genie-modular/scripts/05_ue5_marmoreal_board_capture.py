"""Capture the real Marmoreal board at a measured 55 degrees. No S08 package writes."""

import math
import json
import traceback
import subprocess
import hashlib
import sys
from pathlib import Path

import unreal as u

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
import thegenie_contract as pc

sys.path.insert(0, str(pc.ROOT / ".agents/skills/character-model-polish/scripts"))
import modular_common_ue5 as mcu
from thegenie_capture import SupersampledCapture

TAG = "THEGENIE_BOARD"
META_PATH = pc.WORK / "marmoreal_board_audit.json"
RENDER_DIR = pc.BASE / "renders"
UE_ROOT = pc.UE


def _load(path: str):
    a = u.load_asset(path)
    if a is None:
        raise RuntimeError(f"Failed loading UE5 asset: {path}")
    return a


def _set_cpd(actors, hit_tint=0.0, dissolve=0.0, dissolve_style=0.0):
    for a in actors:
        if a is None or str(a.get_actor_label()).endswith("_ContactAO"):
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


def main(*, game=False):
    level_sub = u.get_editor_subsystem(u.LevelEditorSubsystem)
    requested = "/Game/S08/Maps/S08Arena"
    level = requested if u.EditorAssetLibrary.does_asset_exist(requested) else "/Game/S08/S08Arena"
    arena = pc.ROOT / "unreal/Unmatched/Content" / (level.split("/Game/")[1] + ".umap")
    digest = hashlib.sha256(arena.read_bytes()).hexdigest()
    if not level_sub.load_level(level):
        raise RuntimeError("Cannot load S08Arena")
    world = u.EditorLevelLibrary.get_editor_world()
    if world.get_path_name().split(".")[0] != level:
        raise RuntimeError(world.get_path_name())
    mod = pc.board_block() if game else pc.block()
    ped_sm = _load(mod["pedestalMeshPath"])
    skins = [pc.runtime_skin(mod, i, _load) for i in range(3)]
    ped_s1 = skins[0]["materials"]["Pedestal"]
    mi_ped_rim_s1 = ped_s1[0]
    body_sk = _load(mod["bodyMeshPath"])
    parts_sk = {p["id"]: _load(p["meshPath"]) for p in mod["parts"]}
    sm_meshes = {p["meshPath"].split("/")[-1]: _load(p["meshPath"]) for p in mod["props"]}
    anim_idle = _load(mod["clips"]["Idle"])
    anim_lunge = _load(mod["clips"]["LungeAttack"])
    # Use the exact fighter heights from this checkout, including the hovering
    # Genie. Compare all three plinths at identical depth and magnification.
    budgets = {
        e["key"]: e["budgetUU"]
        for e in json.loads(pc.REGISTRY.read_bytes())["fighters"]
        if e["key"] in ("TheGenie", "KingArthur", "Medusa")
    }
    assert budgets["TheGenie"] == pc.SPEC["budgetUU"]
    board_scale = budgets["TheGenie"] / mod["figureTopUU"]
    compare_y = 92.25
    z_base = 0.0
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
            a.destroy_actor()

    key = u.EditorLevelLibrary.spawn_actor_from_class(
        u.DirectionalLight, u.Vector(0, 0, 500), u.Rotator(pitch=-38.0, yaw=-128.0, roll=0.0)
    )
    key.light_component.set_editor_property("intensity", 4.02)
    key.light_component.set_editor_property("light_color", u.Color(r=255, g=246, b=234, a=255))
    key.light_component.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    key.light_component.set_editor_property("cast_shadows", True)

    fill_face = u.EditorLevelLibrary.spawn_actor_from_class(
        u.DirectionalLight, u.Vector(0, 0, 500), u.Rotator(pitch=-4.0, yaw=-88.0, roll=0.0)
    )
    fill_face.set_actor_label("Temp_CameraFaceFill")
    fill_face.light_component.set_editor_property("intensity", 3.77)
    fill_face.light_component.set_editor_property("light_color", u.Color(r=255, g=246, b=234, a=255))
    fill_face.light_component.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    fill_face.light_component.set_editor_property("cast_shadows", False)
    fill_face.light_component.set_editor_property("specular_scale", 0.24)

    hero_low_fill = u.EditorLevelLibrary.spawn_actor_from_class(
        u.DirectionalLight, u.Vector(0, 0, 500), u.Rotator(pitch=+16.0, yaw=-90.0, roll=0.0)
    )
    hero_low_fill.set_actor_label("Temp_HeroLowFaceFill")
    hero_low_fill.light_component.set_editor_property("intensity", 2.68)
    hero_low_fill.light_component.set_editor_property("light_color", u.Color(r=255, g=246, b=234, a=255))
    hero_low_fill.light_component.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    hero_low_fill.light_component.set_editor_property("cast_shadows", False)
    hero_low_fill.light_component.set_editor_property("specular_scale", 0.18)

    bounce_marble = u.EditorLevelLibrary.spawn_actor_from_class(
        u.DirectionalLight, u.Vector(0, 0, 500), u.Rotator(pitch=+24.0, yaw=-90.0, roll=0.0)
    )
    bounce_marble.set_actor_label("Temp_MarbleGroundBounce")
    bounce_marble.light_component.set_editor_property("intensity", 1.95)
    bounce_marble.light_component.set_editor_property("light_color", u.Color(r=255, g=242, b=226, a=255))
    bounce_marble.light_component.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    bounce_marble.light_component.set_editor_property("cast_shadows", False)
    bounce_marble.light_component.set_editor_property("specular_scale", 0.14)

    sky = u.EditorLevelLibrary.spawn_actor_from_class(
        u.SkyLight, u.Vector(0, 0, 400), u.Rotator(pitch=0.0, yaw=0.0, roll=0.0)
    )
    cube_ib = _load("/Engine/EditorMaterials/AssetViewer/EpicQuadPanorama_CC+EV1")
    sky.light_component.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    sky.light_component.set_editor_property("cubemap", cube_ib)
    sky.light_component.set_editor_property("intensity", 2.12)
    sky.light_component.set_editor_property("lower_hemisphere_color", u.LinearColor(0.68, 0.62, 0.56, 1.0))
    assert sky.light_component.get_editor_property("cubemap") == cube_ib
    sky.light_component.set_editor_property("real_time_capture", False)

    rim = u.EditorLevelLibrary.spawn_actor_from_class(
        u.DirectionalLight, u.Vector(0, 0, 500), u.Rotator(pitch=-18.0, yaw=82.0, roll=0.0)
    )
    rim.light_component.set_editor_property("intensity", 3.32)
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
    if game:
        m_ao = _load(UE_ROOT + "/Materials/M_Board_ContactAO")
    else:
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

    def _spawn_board_unit(label, xy, yaw, cfg, anim, t_anim, hit_t=0.0, diss=0.0, dstyle=0.0, ped_mats=None):
        p_mats = ped_mats or ped_s1
        loc = u.Vector(xy[0], xy[1], z_base)
        rot = u.Rotator(pitch=0.0, yaw=yaw, roll=0.0)
        _, grp = mcu.spawn_modular_character(
            label, loc, rot, body_sk, parts_sk, sm_meshes, cfg, anim, t_anim, ped_sm, p_mats[0]
        )
        for idx, pm in enumerate(p_mats):
            grp[-1].static_mesh_component.set_material(idx, pm)
        grp[0].set_actor_scale3d(u.Vector(board_scale, board_scale, board_scale))
        grp[-1].set_actor_scale3d(u.Vector(board_scale, board_scale, board_scale))
        if hit_t > 0.0 or diss > 0.0:
            _set_cpd(grp, hit_tint=hit_t, dissolve=diss, dissolve_style=dstyle)
        ao_a = u.EditorLevelLibrary.spawn_actor_from_class(
            u.StaticMeshActor,
            u.Vector(xy[0] - 2.0, xy[1] + 2.5, 0.08),
            u.Rotator(pitch=0.0, yaw=0.0, roll=0.0),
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
        sm = u.load_asset(mesh_path)
        if sm is None:
            raise RuntimeError(mesh_path)
        neighbour_scale = board_scale * budget_uu / pc.SPEC["budgetUU"]
        ped_h_board = 21.0 * neighbour_scale
        a_nped = u.EditorLevelLibrary.spawn_actor_from_class(
            u.StaticMeshActor, u.Vector(xy[0], xy[1], z_base), u.Rotator(pitch=0.0, yaw=yaw_deg, roll=0.0)
        )
        a_nped.set_actor_label(f"{label}_BasePlinth")
        a_nped.static_mesh_component.set_static_mesh(ped_sm)
        a_nped.static_mesh_component.set_material(0, mi_ped_rim_s1)
        a_nped.set_actor_scale3d(u.Vector(neighbour_scale, neighbour_scale, neighbour_scale))

        bb = sm.get_bounding_box()
        h_uu = max(1.0, float(bb.max.z - bb.min.z))
        sc = (budget_uu - ped_h_board) / h_uu
        z_off = ped_h_board - float(bb.min.z) * sc
        a = u.EditorLevelLibrary.spawn_actor_from_class(
            u.StaticMeshActor, u.Vector(xy[0], xy[1], z_off), u.Rotator(pitch=0.0, yaw=yaw_deg, roll=0.0)
        )
        a.set_actor_label(label)
        a.static_mesh_component.set_static_mesh(sm)
        a.set_actor_scale3d(u.Vector(sc, sc, sc))
        ao_n = u.EditorLevelLibrary.spawn_actor_from_class(
            u.StaticMeshActor,
            u.Vector(xy[0] - 2.0, xy[1] + 2.5, 0.08),
            u.Rotator(pitch=0.0, yaw=0.0, roll=0.0),
        )
        ao_n.set_actor_label(f"{label}_ContactAO")
        ao_n.static_mesh_component.set_static_mesh(plane_sm)
        ao_n.static_mesh_component.set_material(0, m_ao)
        ao_n.static_mesh_component.set_cast_shadow(False)
        ao_sc_n = (0.505 * 2.0 * neighbour_scale) * 1.32
        ao_n.set_actor_scale3d(u.Vector(ao_sc_n, ao_sc_n, 1.0))
        mcu.log(
            TAG,
            f"Spawned read-only scale neighbor {label} on matching tabletop base: raw_h={h_uu:.2f}cm -> sc={sc:.4f} (total {budget_uu:.1f} UU!)",
        )
        return [a_nped, a, ao_n]

    g_n1 = _spawn_neighbor_hero_ro(
        "Neighbor_KingArthur_RO",
        "/Game/PipelineCandidates/KingArthur/HP2/king-arthur-h2-tripo-4f059621-tex8k-pbr-clean.king-arthur-h2-tripo-4f059621-tex8k-pbr-clean",
        (-122.0, compare_y),
        15.0,
        budget_uu=budgets["KingArthur"],
    )

    g1 = _spawn_board_unit("Board_TheGenie_Classic", (-3.0, compare_y), 99.0, skins[0], anim_idle, 0.625)
    g2 = _spawn_board_unit("Board_TheGenie_Lunge", (-4.0, -59.0), 137.0, skins[0], anim_lunge, 7 / 24)
    g3 = _spawn_board_unit("Board_TheGenie_Moonlit", (-81.8, -0.7), 54.0, skins[1], anim_idle, 0.625)
    g5 = _spawn_board_unit("Board_TheGenie_Ember", (73.0, -0.7), 131.0, skins[2], anim_idle, 0.625)
    g_n2 = _spawn_neighbor_hero_ro(
        "Neighbor_Medusa_RO",
        "/Game/PipelineCandidates/Medusa/HPLD/SM_Medusa_HP_Showcase.SM_Medusa_HP_Showcase",
        (115.0, compare_y),
        -18.0,
        budget_uu=budgets["Medusa"],
    )

    if not g_n1 or not g_n2:
        raise RuntimeError("Both neighbours required")
    distance = 465.0
    angle = math.radians(55)
    shots = [
        dict(
            name="06_marmoreal_board_55deg.png",
            res=(3840, 2160),
            loc=(-3.0, 25.0 + distance * math.cos(angle), 28.0 + distance * math.sin(angle)),
            tgt=(-3.0, 25.0, 28.0),
            fov=45.0,
            visible_groups=None,
        )
    ]
    audit = dict(
        hero="TheGenie",
        board="Marmoreal",
        level=level,
        requested_level=requested,
        board_scale=board_scale,
        camera_deg=55.0,
        camera=shots[0],
        registry_budgets_uu=budgets,
        same_depth_row_y=compare_y,
        measured_plinth_diameter_uu={
            name: 2 * ped_sm.get_bounding_box().max.x * actor.get_actor_scale3d().x
            for name, actor in (("KingArthur", g_n1[0]), ("TheGenie", g1[-2]), ("Medusa", g_n2[0]))
        },
        scale_neighbors_ro=["KingArthur", "Medusa"],
        saved_s08_arena=False,
        board_material=mi_marm.get_path_name(),
        sky_cubemap=cube_ib.get_path_name(),
        map_sha256_before=digest,
        world=world.get_path_name(),
    )

    class ReadOnlyCapture(SupersampledCapture):
        def finish(self, ok=True):
            if ok:
                try:
                    subprocess.run(
                        ["python", str(SCRIPT_DIR / "panels.py"), "--board"] + (["--game"] if game else []),
                        check=True,
                        creationflags=subprocess.CREATE_NO_WINDOW,
                    )
                except Exception:
                    u.log_error(traceback.format_exc())
                    ok = False
            after = hashlib.sha256(arena.read_bytes()).hexdigest()
            self.audit["map_sha256_after"] = after
            super().finish(ok and digest == after)

    target = pc.BASE / "board/renders" if game else RENDER_DIR
    meta = pc.WORK / "board_marmoreal.json" if game else META_PATH
    ReadOnlyCapture(world, shots, target, meta, audit, {"all": g_n1 + g1 + g2 + g3 + g5 + g_n2})


if __name__ == "__main__":
    main()
