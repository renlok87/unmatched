#!/usr/bin/env python3
"""Step 3: Strictly Read-Only Real Marmoreal 55-deg Gameplay Board Capture for Modular Ancient Leshen (ASSET-ANCIENT-LESHEN-001).

NEVER saves /Game/S08/Maps/S08Arena or any asset inside /Game/S08/!
Spawns 4 modular Ancient Leshen miniatures (Classic Idle, Classic LungeAttack @ f8, Frostwood/AshenBlight, AshDissolve)
at exact Unmatched tabletop scale (budgetUU / 180.0 = 85.8 / 180.0 = 0.4767) on real Marmoreal and captures
art/experiments/ancient-leshen-modular/renders/06_marmoreal_board_55deg.png.
"""
import json
import sys
import traceback
from pathlib import Path

import unreal as u

SCRIPT_DIR = Path(__file__).resolve().parent
EXP_ROOT = SCRIPT_DIR.parent
REPO_ROOT = EXP_ROOT.parents[2]
COMMON_DIR = REPO_ROOT / ".agents" / "skills" / "character-model-polish" / "scripts"
sys.path.insert(0, str(COMMON_DIR))

import modular_common_ue5 as mcu

RENDER_DIR = EXP_ROOT / "renders"
META_PATH = EXP_ROOT / "work" / "marmoreal_board_audit.json"

UE_ROOT = "/Game/Experiments/AncientLeshenModular"
UE_MESHES = f"{UE_ROOT}/Meshes"
UE_ANIMS = f"{UE_ROOT}/Animations"
UE_MIS = f"{UE_ROOT}/Materials/Skins"
TAG = "LESHEN_MARMOREAL_RO"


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


def _mats_of(asset):
    if isinstance(asset, u.SkeletalMesh):
        return [m.get_editor_property("material_interface") for m in asset.get_editor_property("materials")]
    out = []
    for i in range(8):
        m = asset.get_material(i)
        if m is None:
            break
        out.append(m)
    return out


def main():
    level_sub = u.get_editor_subsystem(u.LevelEditorSubsystem)
    if not level_sub.load_level("/Game/S08/Maps/S08Arena"):
        raise RuntimeError("Failed loading /Game/S08/Maps/S08Arena (read-only)!")
    world = u.EditorLevelLibrary.get_editor_world()
    mcu.log(TAG, f"Loaded S08Arena (READ-ONLY) world={world.get_name()}")

    plane_sm = _load("/Engine/BasicShapes/Plane.Plane")
    cube_sm = _load("/Engine/BasicShapes/Cube.Cube")
    mi_marm = _load("/Game/EnvMaps/Marmoreal/MI_Marmoreal_MapBoard")
    mi_ped = _load(f"{UE_MIS}/MI_Leshen_Pedestal_Shared")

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
    tray_a.static_mesh_component.set_material(0, mi_ped)

    for a in list(u.EditorLevelLibrary.get_all_level_actors()):
        if isinstance(a, (u.DirectionalLight, u.SkyLight, u.PointLight, u.RectLight, u.PostProcessVolume)):
            a.destroy_actor()

    key = u.EditorLevelLibrary.spawn_actor_from_class(
        u.DirectionalLight, u.Vector(0, 0, 500), u.Rotator(pitch=-48.0, yaw=-125.0, roll=0.0)
    )
    key.light_component.set_editor_property("intensity", 8.20)
    key.light_component.set_editor_property("light_color", u.Color(255, 246, 236, 255))
    key.light_component.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    key.light_component.set_editor_property("cast_shadows", True)

    # Focused frontal fill balanced so key casts crisp dark grounded plinth shadows across Marmoreal tiles!
    fill_front = u.EditorLevelLibrary.spawn_actor_from_class(
        u.DirectionalLight, u.Vector(0, 0, 500), u.Rotator(pitch=-24.0, yaw=-70.0, roll=0.0)
    )
    fill_front.light_component.set_editor_property("intensity", 0.90)
    fill_front.light_component.set_editor_property("light_color", u.Color(242, 248, 255, 255))
    fill_front.light_component.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    fill_front.light_component.set_editor_property("cast_shadows", False)

    sky = u.EditorLevelLibrary.spawn_actor_from_class(u.SkyLight, u.Vector(0, 0, 400), u.Rotator(pitch=0.0, yaw=0.0, roll=0.0))
    cube_ib = u.load_asset("/Engine/EditorMaterials/AssetViewer/EpicQuadPanorama_CC+EV1")
    if cube_ib is not None:
        sky.light_component.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
        sky.light_component.set_editor_property("cubemap", cube_ib)
        sky.light_component.set_editor_property("intensity", 1.05)
    else:
        sky.light_component.set_editor_property("source_type", u.SkyLightSourceType.SLS_CAPTURED_SCENE)
        sky.light_component.set_editor_property("intensity", 1.05)
    sky.light_component.set_editor_property("real_time_capture", False)

    rim = u.EditorLevelLibrary.spawn_actor_from_class(
        u.DirectionalLight, u.Vector(0, 0, 500), u.Rotator(pitch=-24.0, yaw=65.0, roll=0.0)
    )
    rim.light_component.set_editor_property("intensity", 2.60)
    rim.light_component.set_editor_property("light_color", u.Color(232, 242, 255, 255))
    rim.light_component.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    rim.light_component.set_editor_property("cast_shadows", False)

    ppv = u.EditorLevelLibrary.spawn_actor_from_class(u.PostProcessVolume, u.Vector(0, 0, 100), u.Rotator(pitch=0.0, yaw=0.0, roll=0.0))
    ppv.set_editor_property("unbound", True)
    s = ppv.get_editor_property("settings")
    s.set_editor_property("override_auto_exposure_method", True)
    s.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_HISTOGRAM)
    s.set_editor_property("override_auto_exposure_min_brightness", True)
    s.set_editor_property("auto_exposure_min_brightness", 1.0)
    s.set_editor_property("override_auto_exposure_max_brightness", True)
    s.set_editor_property("auto_exposure_max_brightness", 1.0)
    s.set_editor_property("override_auto_exposure_bias", True)
    s.set_editor_property("auto_exposure_bias", 0.05)
    ppv.set_editor_property("settings", s)

    body_sk = _load(f"{UE_MESHES}/SK_AncientLeshen_Body")
    parts_sk = {
        k: _load(f"{UE_MESHES}/SK_AncientLeshen_{k}")
        for k in ("SkullAntlers", "Claws", "MossWraps", "ShoulderBranches", "RitualFetishes", "BlightMantle", "FrostCrystals")
    }
    sm_meshes = {
        "SM_AncientLeshen_Prop_CrowShoulder": _load(f"{UE_MESHES}/SM_AncientLeshen_Prop_CrowShoulder"),
        "SM_AncientLeshen_Prop_CrowForearmR": _load(f"{UE_MESHES}/SM_AncientLeshen_Prop_CrowForearmR"),
        "SM_AncientLeshen_Prop_CrowForearmL": _load(f"{UE_MESHES}/SM_AncientLeshen_Prop_CrowForearmL"),
        "SM_AncientLeshen_Pedestal":          _load(f"{UE_MESHES}/SM_AncientLeshen_Pedestal"),
    }
    anim_idle = _load(f"{UE_ANIMS}/Anim_AncientLeshen_Idle")
    anim_lunge = _load(f"{UE_ANIMS}/Anim_AncientLeshen_LungeAttack")

    s1_mats = {
        "Body": _mats_of(body_sk),
        **{k: _mats_of(sk) for k, sk in parts_sk.items()},
        "CrowShoulder": _mats_of(sm_meshes["SM_AncientLeshen_Prop_CrowShoulder"]),
        "CrowForearmR": _mats_of(sm_meshes["SM_AncientLeshen_Prop_CrowForearmR"]),
        "CrowForearmL": _mats_of(sm_meshes["SM_AncientLeshen_Prop_CrowForearmL"]),
    }
    all_props = [
        ("CrowShoulder", "SM_AncientLeshen_Prop_CrowShoulder", "Socket_ShoulderL_Crow"),
        ("CrowForearmR", "SM_AncientLeshen_Prop_CrowForearmR", "Socket_ForearmR_Crow"),
        ("CrowForearmL", "SM_AncientLeshen_Prop_CrowForearmL", "Socket_ForearmL_Crow"),
    ]
    s1_cfg = {"id": "classic", "hidden_parts": ["RitualFetishes", "BlightMantle", "FrostCrystals"], "props": all_props, "materials": s1_mats}
    s2_cfg = {
        "id": "frostwood",
        "hidden_parts": ["RitualFetishes", "BlightMantle"],
        "props": all_props,
        "materials": {
            "Body": [_load(f"{UE_MIS}/MI_Skin2_Trunk"), _load(f"{UE_MIS}/MI_Skin2_ArmL"), _load(f"{UE_MIS}/MI_Skin2_ArmR")],
            "SkullAntlers": [_load(f"{UE_MIS}/MI_Skin2_Skull"), _load(f"{UE_MIS}/MI_Skin2_AntlerL"), _load(f"{UE_MIS}/MI_Skin2_AntlerR")],
            "Claws": [_load(f"{UE_MIS}/MI_Skin2_ClawL"), _load(f"{UE_MIS}/MI_Skin2_ClawR")],
            "MossWraps": [_load(f"{UE_MIS}/MI_Skin2_MossWraps")],
            "ShoulderBranches": [_load(f"{UE_MIS}/MI_Skin2_Branches")],
            "RitualFetishes": [_load(f"{UE_MIS}/MI_Skin2_FetishCord"), _load(f"{UE_MIS}/MI_Skin2_Fetishes")],
            "BlightMantle": [_load(f"{UE_MIS}/MI_Skin2_BlightMantle")],
            "FrostCrystals": [_load(f"{UE_MIS}/MI_Skin2_FrostCrystals"), _load(f"{UE_MIS}/MI_Skin2_FetishCord")],
            "CrowShoulder": [_load(f"{UE_MIS}/MI_Skin2_Crow")],
            "CrowForearmR": [_load(f"{UE_MIS}/MI_Skin2_CrowArmR")],
            "CrowForearmL": [_load(f"{UE_MIS}/MI_Skin2_CrowArmL")],
        },
    }

    s3_cfg = {
        "id": "ashen_blight",
        "hidden_parts": ["MossWraps", "ShoulderBranches", "FrostCrystals"],
        "props": all_props,
        "materials": {
            "Body": [_load(f"{UE_MIS}/MI_Skin3_Trunk"), _load(f"{UE_MIS}/MI_Skin3_ArmL"), _load(f"{UE_MIS}/MI_Skin3_ArmR")],
            "SkullAntlers": [_load(f"{UE_MIS}/MI_Skin3_Skull"), _load(f"{UE_MIS}/MI_Skin3_AntlerL"), _load(f"{UE_MIS}/MI_Skin3_AntlerR")],
            "Claws": [_load(f"{UE_MIS}/MI_Skin3_ClawL"), _load(f"{UE_MIS}/MI_Skin3_ClawR")],
            "MossWraps": [_load(f"{UE_MIS}/MI_Skin3_MossWraps")],
            "ShoulderBranches": [_load(f"{UE_MIS}/MI_Skin3_Branches")],
            "RitualFetishes": [_load(f"{UE_MIS}/MI_Skin3_FetishCord"), _load(f"{UE_MIS}/MI_Skin3_Fetishes")],
            "BlightMantle": [_load(f"{UE_MIS}/MI_Skin3_BlightMantle")],
            "FrostCrystals": [_load(f"{UE_MIS}/MI_Skin3_FrostCrystals"), _load(f"{UE_MIS}/MI_Skin3_FetishCord")],
            "CrowShoulder": [_load(f"{UE_MIS}/MI_Skin3_Crow")],
            "CrowForearmR": [_load(f"{UE_MIS}/MI_Skin3_CrowArmR")],
            "CrowForearmL": [_load(f"{UE_MIS}/MI_Skin3_CrowArmL")],
        },
    }

    # F1 FIX: Exact S08HeroesV2::ModularScale (85.8 / 191.8 = 0.44734) and ZERO manual Z lift!
    # SM_AncientLeshen_Pedestal sits at Z=[0.0, +11.8cm] natively, so spawning at Z=0.0 matches real AS08FighterActor 1:1!
    board_scale = 85.8 / 191.8
    z_base = 0.0
    ped_top_uu = 11.8 * board_scale

    # P1-6 FIX: Deeper dense contact-AO grounding skirt right beneath sunlit pedestal chamfer on bright cyan/lime Marmoreal circles!
    m_ao = mcu.begin_mat(f"{UE_ROOT}/Materials", "M_Board_ContactAO", two_sided=False, blend_mode=u.BlendMode.BLEND_TRANSLUCENT, shading_model=u.MaterialShadingModel.MSM_UNLIT)
    g_ao = mcu.MatGraph(m_ao)
    uv_ao = g_ao.uv(0, -400, 0)
    c_ao = g_ao.custom(
        "RadialContactAO", u.CustomMaterialOutputType.CMOT_FLOAT1, ("UV",),
        "float d = length((UV - float2(0.5, 0.5)) * 2.0); float tight = 1.0 - smoothstep(0.68, 0.90, d); float soft = 1.0 - smoothstep(0.50, 1.0, d); return saturate(tight * 0.58 + soft * 0.46) * 0.90;",
        -160, 0,
    )
    g_ao.conn(uv_ao, "", c_ao, "UV")
    g_ao.prop(g_ao.vector("ShadowCol", (0.008, 0.010, 0.014, 1.0), -160, -140), "RGB", u.MaterialProperty.MP_EMISSIVE_COLOR)
    g_ao.prop(c_ao, "", u.MaterialProperty.MP_OPACITY)
    u.MaterialEditingLibrary.recompile_material(m_ao)
    mcu.save_asset(m_ao)

    mi_ped_soil_s1 = _load(f"{UE_MIS}/MI_Skin1_PedestalSoil")
    mi_ped_s2 = _load(f"{UE_MIS}/MI_Skin2_Pedestal")
    mi_ped_soil_s2 = _load(f"{UE_MIS}/MI_Skin2_PedestalSoil")
    mi_ped_s3 = _load(f"{UE_MIS}/MI_Skin3_Pedestal")
    mi_ped_soil_s3 = _load(f"{UE_MIS}/MI_Skin3_PedestalSoil")

    def _spawn_board_unit(label, xy, yaw, cfg, anim, t_anim, hit_t=0.0, diss=0.0, dstyle=0.0, ped_mats=None):
        p_mats = ped_mats or [mi_ped, mi_ped_soil_s1]
        loc = u.Vector(xy[0], xy[1], z_base)
        rot = u.Rotator(pitch=0.0, yaw=yaw, roll=0.0)
        _, grp = mcu.spawn_modular_character(
            label, loc, rot, body_sk, parts_sk, sm_meshes, cfg, anim, t_anim,
            sm_meshes["SM_AncientLeshen_Pedestal"], p_mats[0]
        )
        for idx, pm in enumerate(p_mats):
            grp[-1].static_mesh_component.set_material(idx, pm)
        grp[0].set_actor_scale3d(u.Vector(board_scale, board_scale, board_scale))
        grp[-1].set_actor_scale3d(u.Vector(board_scale, board_scale, board_scale))
        for a in grp:
            if a is not None and "_Crow" in str(a.get_actor_label()):
                a.set_actor_scale3d(u.Vector(board_scale, board_scale, board_scale))
        if hit_t > 0.0 or diss > 0.0:
            _set_cpd(grp, hit_tint=hit_t, dissolve=diss, dissolve_style=dstyle)
        # Spawn crisp radial contact-AO grounding disc flush under the pedestal rim on Marmoreal!
        ao_a = u.EditorLevelLibrary.spawn_actor_from_class(
            u.StaticMeshActor, u.Vector(xy[0] - 2.0, xy[1] + 2.5, 0.08), u.Rotator(pitch=0.0, yaw=0.0, roll=0.0)
        )
        ao_a.set_actor_label(f"{label}_ContactAO")
        ao_a.static_mesh_component.set_static_mesh(plane_sm)
        ao_a.static_mesh_component.set_material(0, m_ao)
        ao_a.static_mesh_component.set_cast_shadow(False)
        ao_sc = (0.47 * 2.0 * board_scale) * 1.24  # Plane is 100cm wide -> matches 1.24x pedestal diameter for rich contact shadow lip!
        ao_a.set_actor_scale3d(u.Vector(ao_sc, ao_sc, 1.0))
        grp.append(ao_a)
        return grp

    # R13 P2-1 + P2-2 FIX: Symmetric 5-circle unobstructed Marmoreal formation (moved Dissolve to open mid-left circle (-76, +24) completely away from 3D ladder; Frost yaw=94 frames BOTH crystal pendants cleanly!)
    g1 = _spawn_board_unit("Board_Leshen_Classic",     (-148.0,   84.0),  68.0, s1_cfg, anim_idle,  0.50)
    g2 = _spawn_board_unit("Board_Leshen_Lunge",       (  -4.0,  -36.0),  52.0, s1_cfg, anim_lunge, 0.3333)
    g3 = _spawn_board_unit("Board_Leshen_Frost",       ( 148.0,   84.0), 108.0, s2_cfg, anim_idle,  0.50, ped_mats=[mi_ped_s2, mi_ped_soil_s2])
    g4 = _spawn_board_unit("Board_Leshen_Dissolve",    ( -76.0,   24.0),  84.0, s1_cfg, anim_idle,  0.50, diss=0.108, dstyle=1.0)
    g5 = _spawn_board_unit("Board_Leshen_AshenBlight", (  74.0,   24.0), 104.0, s3_cfg, anim_idle,  0.50, ped_mats=[mi_ped_s3, mi_ped_soil_s3])

    # Crisp board-scale rounded glowing ember droplets & dark ash splinters around Board_Leshen_Dissolve at (-76, +24)
    cone_sm = _load("/Engine/BasicShapes/Cone.Cone")
    sphere_sm = _load("/Engine/BasicShapes/Sphere.Sphere")
    m_spark = _load(f"{UE_ROOT}/Materials/M_Leshen_EmberSpark")
    m_ash = _load(f"{UE_ROOT}/Materials/M_Leshen_AshFlake")
    bx, by = -76.0, 24.0
    board_vfx = []
    b_embers = [
        (-18,  8, 12, 0.011, 0.007, 0.032), (-12, 12, 18, 0.010, 0.007, 0.028), ( -4, 14, 15, 0.011, 0.007, 0.034),
        (  4, 14, 22, 0.010, 0.006, 0.028), ( 12, 12, 16, 0.011, 0.007, 0.032), ( 18,  8, 26, 0.010, 0.006, 0.026),
        (-22,  4, 28, 0.010, 0.006, 0.028), (-14, 10, 32, 0.009, 0.006, 0.026), ( -6, 16, 36, 0.010, 0.006, 0.026),
        (  6, 16, 34, 0.009, 0.006, 0.026), ( 16, 10, 40, 0.009, 0.006, 0.024), ( 22,  4, 32, 0.010, 0.006, 0.026),
        (-16, -2, 20, 0.010, 0.007, 0.030), ( -8,  2, 26, 0.010, 0.006, 0.028), (  8,  4, 28, 0.010, 0.006, 0.028),
        ( 16, -2, 22, 0.010, 0.006, 0.026), (-20, 12, 42, 0.009, 0.006, 0.024), ( -2, 18, 48, 0.009, 0.006, 0.024),
        ( 12, 14, 52, 0.008, 0.005, 0.022), (-10, 14, 56, 0.008, 0.005, 0.022), ( 20, 12, 46, 0.009, 0.006, 0.024),
        (  0, 12, 24, 0.011, 0.007, 0.032), (-14,  6, 14, 0.011, 0.007, 0.030), ( 10,  8, 18, 0.011, 0.007, 0.030),
    ]
    b_ash = [
        (-16, 10, 24, 0.016, 0.006, 0.022), ( -6, 14, 30, 0.015, 0.006, 0.020), (  6, 14, 28, 0.016, 0.006, 0.021),
        ( 16, 10, 34, 0.015, 0.005, 0.019), (-20,  6, 38, 0.014, 0.005, 0.019), ( -8, 16, 44, 0.014, 0.005, 0.018),
        (  8, 16, 46, 0.014, 0.005, 0.018), ( 20,  6, 42, 0.014, 0.005, 0.018), (-12, 12, 54, 0.013, 0.005, 0.017),
        (  2, 16, 58, 0.013, 0.004, 0.016), ( 14, 12, 52, 0.013, 0.005, 0.017), (-18,  2, 32, 0.015, 0.005, 0.019),
        ( 18,  2, 30, 0.015, 0.005, 0.019), ( -4,  8, 40, 0.014, 0.005, 0.018), (  6,  8, 48, 0.013, 0.005, 0.017),
        (-14, 14, 62, 0.012, 0.004, 0.015),
    ]
    for i, (dx, dy, dz, sx, sy, sz) in enumerate(b_embers):
        a = u.EditorLevelLibrary.spawn_actor_from_class(
            u.StaticMeshActor, u.Vector(bx + dx, by + dy, ped_top_uu + dz), u.Rotator(pitch=22 * ((i % 3) - 1), yaw=37 * i, roll=18 * ((i % 2) * 2 - 1))
        )
        a.set_actor_label(f"Board_DissolveSpark_{i:02d}")
        a.static_mesh_component.set_static_mesh(sphere_sm)
        a.static_mesh_component.set_material(0, m_spark)
        a.static_mesh_component.set_cast_shadow(False)
        a.set_actor_scale3d(u.Vector(sx * 0.72, sy * 0.90, sz * 0.65))
        board_vfx.append(a)
    for i, (dx, dy, dz, sx, sy, sz) in enumerate(b_ash):
        a = u.EditorLevelLibrary.spawn_actor_from_class(
            u.StaticMeshActor, u.Vector(bx + dx, by + dy, ped_top_uu + dz), u.Rotator(pitch=34 * ((i % 3) - 1), yaw=43 * i, roll=28 * ((i % 2) * 2 - 1))
        )
        a.set_actor_label(f"Board_DissolveAsh_{i:02d}")
        a.static_mesh_component.set_static_mesh(cone_sm)
        a.static_mesh_component.set_material(0, m_ash)
        a.static_mesh_component.set_cast_shadow(False)
        a.set_actor_scale3d(u.Vector(sx, sy, sz))
        board_vfx.append(a)

    # Exact -55 deg gameplay camera angle over Marmoreal garden zone (R15 P2-1: clean ~45px top viewport breathing room above top-center antlers!)
    shots = [
        {
            "name": "06_marmoreal_board_55deg.png",
            "res": (1920, 1080),
            "loc": (0.0, 396.0, 492.0),
            "tgt": (0.0, 42.0, 48.0),
            "fov": 44.5,
            "visible_groups": None,
        }
    ]
    audit = {"hero": "AncientLeshen", "board": "Marmoreal", "board_scale": round(board_scale, 5), "saved_s08_arena": False}
    mcu.UE5ShowcaseCaptureV2(world, shots, RENDER_DIR, META_PATH, audit, {"all": g1 + g2 + g3 + g4 + g5 + board_vfx})


if __name__ == "__main__":
    try:
        main()
    except Exception:
        u.log_error(traceback.format_exc())
        w = u.EditorLevelLibrary.get_editor_world()
        if w:
            u.SystemLibrary.execute_console_command(w, "QUIT_EDITOR")
