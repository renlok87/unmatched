#!/usr/bin/env python3
"""Read-Only Real Marmoreal 55-deg Board Capture for Modular Alice (ASSET-ALICE-001)!

STRICTLY READ-ONLY on /Game/S08/Maps/S08Arena:
  - NEVER saves S08Arena.umap or any asset inside /Game/S08/!
  - Loads /Game/S08/Maps/S08Arena, mounts the real /Game/EnvMaps/Marmoreal/MI_Marmoreal_MapBoard
    surface (891.333 x 577.333 uu) with marmoreal-night lighting, spawns 4 modular Alice miniatures
    (WonderlandClassic Idle, WonderlandClassic LungeAttack, CapeOff, Ash Dissolve) on central Marmoreal
    tiles (M17, M18, M22, M15) at Unmatched tabletop scale (scale=0.526, Z_BASE=14.0*0.526+0.1), with
    directional contact shadows, and captures:
      - 09_marmoreal_board_55deg_wide.png (1920x1080, exact -55 deg pitch gameplay camera)
      - marmoreal_board_meta.json (projected 2D pixel coordinates for exact 2x nearest-neighbor crops!)
"""
import json
import math
import random
import sys
import traceback
from pathlib import Path

import unreal as u

SCRIPT_DIR = Path(__file__).resolve().parent
HERO_DIR = SCRIPT_DIR.parent
REPO_ROOT = HERO_DIR.parents[2]
COMMON_DIR = REPO_ROOT / ".agents" / "skills" / "character-model-polish" / "scripts"
sys.path.insert(0, str(COMMON_DIR))

import modular_common_ue5 as mcu

ASM_DIR = HERO_DIR / "assembly"
RENDER_DIR = ASM_DIR / "renders" / "ue5"
META_PATH = ASM_DIR / "work_ue5" / "marmoreal_board_meta.json"

UE_ROOT = "/Game/Experiments/AliceModular"
UE_MESHES = f"{UE_ROOT}/Meshes"
UE_ANIMS = f"{UE_ROOT}/Animations"
UE_MATS = f"{UE_ROOT}/Materials"
UE_MIS = f"{UE_ROOT}/Materials/Skins"
TAG = "ALICE_MARMOREAL_RO"


def _load(path: str):
    a = u.load_asset(path)
    if a is None:
        raise RuntimeError(f"Failed loading UE5 asset: {path}")
    return a


def _set_cpd_on_group(actors, hit_tint=0.0, dissolve=0.0, dissolve_style=0.0):
    root_loc = actors[0].get_actor_location() if actors else u.Vector(0, 0, 0)
    root_scl = float(actors[0].get_actor_scale3d().z) if actors else 1.0
    for a in actors:
        if str(a.get_actor_label()).endswith("_Pedestal"):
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
            c.set_custom_primitive_data_float(15, float(root_loc.x))
            c.set_custom_primitive_data_float(16, float(root_loc.y))
            c.set_custom_primitive_data_float(17, float(root_loc.z))
            c.set_custom_primitive_data_float(18, float(root_scl))


def _project_world_to_pixel(pt: u.Vector, cam_loc: u.Vector, cam_rot: u.Rotator, fov_deg: float, w: int, h: int):
    fwd = cam_rot.get_forward_vector().normal()
    right = cam_rot.get_right_vector().normal()
    up = cam_rot.get_up_vector().normal()
    rel = pt - cam_loc
    z_c = rel.dot(fwd)
    if z_c <= 1.0:
        return [w // 2, h // 2]
    x_c = rel.dot(right)
    y_c = rel.dot(up)
    half_w = math.tan(math.radians(fov_deg * 0.5))
    half_h = half_w * (float(h) / float(w))
    ndc_x = x_c / (z_c * half_w)
    ndc_y = y_c / (z_c * half_h)
    px = int(round((ndc_x * 0.5 + 0.5) * w))
    py = int(round((0.5 - ndc_y * 0.5) * h))
    return [px, py]


def main():
    level_sub = u.get_editor_subsystem(u.LevelEditorSubsystem)
    if not level_sub.load_level("/Game/S08/Maps/S08Arena"):
        raise RuntimeError("Failed loading /Game/S08/Maps/S08Arena (read-only)!")
    world = u.EditorLevelLibrary.get_editor_world()
    mcu.log(TAG, f"Loaded S08Arena (READ-ONLY) world={world.get_name()}")

    plane_sm = _load("/Engine/BasicShapes/Plane.Plane")
    cube_sm = _load("/Engine/BasicShapes/Cube.Cube")
    mi_marm = _load("/Game/EnvMaps/Marmoreal/MI_Marmoreal_MapBoard")
    mi_ped = _load(f"{UE_MIS}/MI_Alice_Pedestal_Stone")

    # 1. Real Marmoreal Board Plane (891.333 x 577.333 uu at Z=0) + stone tray surround (in-memory only!)
    # CRITICAL: ALWAYS use keyword args pitch/yaw/roll in UE 5.9 u.Rotator!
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

    void_a = u.EditorLevelLibrary.spawn_actor_from_class(
        u.StaticMeshActor, u.Vector(0.0, 0.0, -70.0), u.Rotator(pitch=0.0, yaw=0.0, roll=0.0)
    )
    void_a.set_actor_label("Temp_Marmoreal_NightTable")
    void_a.static_mesh_component.set_static_mesh(cube_sm)
    void_a.set_actor_scale3d(u.Vector(45.0, 45.0, 1.0))
    void_a.static_mesh_component.set_material(0, mi_ped)

    # 2. Marmoreal-night lighting (memory-only, NEVER saved!)
    for a in list(u.EditorLevelLibrary.get_all_level_actors()):
        if isinstance(a, (u.DirectionalLight, u.SkyLight, u.PointLight, u.RectLight, u.PostProcessVolume)):
            a.destroy_actor()

    # V2 Balanced 55-deg Marmoreal Face & Board Lighting: gentler -36 deg front-3/4 key eliminates deep gaunt brow shadows
    # while keeping crisp directional plinth contact shadows & bold gleaming Vorpal Blade contrast!
    key = u.EditorLevelLibrary.spawn_actor_from_class(
        u.DirectionalLight, u.Vector(0, 0, 500), u.Rotator(pitch=-36.0, yaw=-108.0, roll=0.0)
    )
    key.set_actor_label("Temp_MarmNight_Key")
    key.light_component.set_editor_property("intensity", 2.80)
    key.light_component.set_editor_property("light_color", u.Color(255, 246, 236, 255))
    key.light_component.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    key.light_component.set_editor_property("cast_shadows", True)

    sky = u.EditorLevelLibrary.spawn_actor_from_class(u.SkyLight, u.Vector(0, 0, 400), u.Rotator(pitch=0.0, yaw=0.0, roll=0.0))
    sky.set_actor_label("Temp_MarmNight_Sky")
    cube_ib = _load("/Engine/EditorMaterials/AssetViewer/EpicQuadPanorama_CC+EV1")
    if cube_ib is not None:
        sky.light_component.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
        sky.light_component.set_editor_property("cubemap", cube_ib)
        sky.light_component.set_editor_property("intensity", 2.05)
    else:
        sky.light_component.set_editor_property("source_type", u.SkyLightSourceType.SLS_CAPTURED_SCENE)
        sky.light_component.set_editor_property("intensity", 2.15)
    sky.light_component.set_editor_property("real_time_capture", False)
    sky.light_component.set_editor_property("light_color", u.Color(244, 248, 255, 255))

    # Side-angled blade softbox (gleaming Vorpal Steel at 55-deg WITHOUT blowing out white stone board or apron!)
    blade_box = u.EditorLevelLibrary.spawn_actor_from_class(
        u.RectLight, u.Vector(240, 130, 480), u.MathLibrary.find_look_at_rotation(u.Vector(240, 130, 480), u.Vector(0, 0, 40))
    )
    blade_box.set_actor_label("Temp_Marm_BladeCatchBox")
    blade_box.light_component.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    blade_box.light_component.set_editor_property("intensity_units", u.LightUnits.CANDELAS)
    blade_box.light_component.set_editor_property("intensity", 72.0)
    blade_box.light_component.set_editor_property("light_color", u.Color(248, 251, 255, 255))
    blade_box.light_component.set_editor_property("source_width", 520.0)
    blade_box.light_component.set_editor_property("source_height", 460.0)
    blade_box.light_component.set_editor_property("attenuation_radius", 1600.0)
    blade_box.light_component.set_editor_property("cast_shadows", False)

    front_fill = u.EditorLevelLibrary.spawn_actor_from_class(
        u.RectLight, u.Vector(0, 440, 135), u.MathLibrary.find_look_at_rotation(u.Vector(0, 440, 135), u.Vector(0, 0, 42))
    )
    front_fill.set_actor_label("Temp_Marm_FrontBounce")
    front_fill.light_component.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    front_fill.light_component.set_editor_property("intensity_units", u.LightUnits.CANDELAS)
    front_fill.light_component.set_editor_property("intensity", 88.0)
    front_fill.light_component.set_editor_property("light_color", u.Color(255, 248, 240, 255))
    front_fill.light_component.set_editor_property("source_width", 1100.0)
    front_fill.light_component.set_editor_property("source_height", 480.0)
    front_fill.light_component.set_editor_property("attenuation_radius", 1600.0)
    front_fill.light_component.set_editor_property("cast_shadows", False)

    rim_dir = u.EditorLevelLibrary.spawn_actor_from_class(
        u.DirectionalLight, u.Vector(0, 0, 500), u.Rotator(pitch=-26.0, yaw=52.0, roll=0.0)
    )
    rim_dir.set_actor_label("Temp_MarmNight_RimDir")
    rim_dir.light_component.set_editor_property("intensity", 1.30)
    rim_dir.light_component.set_editor_property("light_color", u.Color(232, 242, 255, 255))
    rim_dir.light_component.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    rim_dir.light_component.set_editor_property("cast_shadows", False)

    for lname, loc, inten, col, rad in (
        ("Temp_Marm_MoonPool",   u.Vector(   0,   0, 380),  44.0, u.Color(232, 242, 255, 255), 1450.0),
        ("Temp_Marm_LanternW",   u.Vector(-320, 140, 180),  40.0, u.Color(255, 236, 204, 255),  980.0),
        ("Temp_Marm_LanternE",   u.Vector( 320,-140, 180),  40.0, u.Color(255, 236, 204, 255),  980.0),
        ("Temp_Marm_HeroAccent", u.Vector( 190, 320, 145),  18.0, u.Color(255, 244, 234, 255), 1400.0),
        ("Temp_Marm_HeroFillL",  u.Vector(-220, 320, 145),  18.0, u.Color(244, 248, 255, 255), 1400.0),
        ("Temp_Marm_BackRim",    u.Vector(   0,-320, 220), 200.0, u.Color(238, 246, 255, 255), 1550.0),
    ):
        pl = u.EditorLevelLibrary.spawn_actor_from_class(u.PointLight, loc, u.Rotator(0, 0, 0))
        pl.set_actor_label(lname)
        pl.light_component.set_editor_property("intensity_units", u.LightUnits.CANDELAS)
        pl.light_component.set_editor_property("intensity", inten)
        pl.light_component.set_editor_property("light_color", col)
        pl.light_component.set_editor_property("attenuation_radius", rad)
        pl.light_component.set_editor_property("cast_shadows", False)

    ppv = u.EditorLevelLibrary.spawn_actor_from_class(u.PostProcessVolume, u.Vector(0, 0, 100), u.Rotator(0, 0, 0))
    ppv.set_actor_label("Temp_MarmNight_PPV")
    ppv.set_editor_property("unbound", True)
    s = ppv.get_editor_property("settings")
    s.set_editor_property("override_auto_exposure_method", True)
    s.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_HISTOGRAM)
    s.set_editor_property("override_auto_exposure_min_brightness", True)
    s.set_editor_property("auto_exposure_min_brightness", 1.0)
    s.set_editor_property("override_auto_exposure_max_brightness", True)
    s.set_editor_property("auto_exposure_max_brightness", 1.0)
    s.set_editor_property("override_auto_exposure_bias", True)
    s.set_editor_property("auto_exposure_bias", -0.10)
    ppv.set_editor_property("settings", s)

    # 3. Load Alice modular assets
    body_sk = _load(f"{UE_MESHES}/SK_Alice_Body")
    parts_sk = {k: _load(f"{UE_MESHES}/SK_Alice_{k}") for k in (
        "Eye_L", "Eye_R", "EyeShell", "EyeEdge", "Eyelashes", "Eyebrows", "Teeth",
        "HairBare", "HeadbandBow", "DressApronBoots", "Capelet",
    )}
    sm_meshes = {
        "SM_Alice_VorpalBlade": _load(f"{UE_MESHES}/SM_Alice_VorpalBlade"),
        "SM_Alice_Scabbard":    _load(f"{UE_MESHES}/SM_Alice_Scabbard"),
        "SM_Alice_VialKey":     _load(f"{UE_MESHES}/SM_Alice_VialKey"),
        "SM_Alice_Pedestal":    _load(f"{UE_MESHES}/SM_Alice_Pedestal"),
    }
    anim_idle  = _load(f"{UE_ANIMS}/Anim_Alice_Idle")
    anim_lunge = _load(f"{UE_ANIMS}/Anim_Alice_LungeAttack")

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

    s1_mats = {
        "Body": _mats_of(body_sk),
        **{k: _mats_of(sk) for k, sk in parts_sk.items()},
        "VorpalBlade": _mats_of(sm_meshes["SM_Alice_VorpalBlade"]),
        "Scabbard":    _mats_of(sm_meshes["SM_Alice_Scabbard"]),
        "VialKey":     _mats_of(sm_meshes["SM_Alice_VialKey"]),
    }
    s1_cfg = {
        "id": "WonderlandClassic",
        "hidden_parts": [],
        "props": [
            ("VorpalBlade", "SM_Alice_VorpalBlade", "Socket_Weapon_R"),
            ("Scabbard",    "SM_Alice_Scabbard",    "Socket_Hip_R"),
            ("VialKey",     "SM_Alice_VialKey",     "Socket_Hip_L"),
        ],
        "materials": s1_mats,
    }
    s3_mats = dict(s1_mats)
    s3_mats["Body"] = [_load(f"{UE_MIS}/MI_Alice_Head_Skin"), _load(f"{UE_MIS}/MI_Alice_Body_CapeOff")]
    s3_cfg = {
        "id": "CapeOff",
        "hidden_parts": ["Capelet", "HeadbandBow"],
        "props": list(s1_cfg["props"]),
        "materials": s3_mats,
    }

    # 4. Spawn 4 Alice miniatures at tabletop scale (0.526)! Pedestal height = 14.0cm -> Z_BASE = 14.0*0.526+0.1!
    SCALE = 0.526
    Z_BASE = 14.0 * SCALE + 0.1

    def _tile_xy(px, py):
        return (-(px - 668.5) * (2.0 / 3.0), -(py - 433.0) * (2.0 / 3.0))

    placements = [
        ("Classic_Idle",     _tile_xy(556.4, 435.7), 104.0, s1_cfg, anim_idle,  0.04, 0.0),  # M17
        ("Classic_Lunge",    _tile_xy(790.6, 436.3), 118.0, s1_cfg, anim_lunge, 0.58, 0.0),  # M18 (heroic 3/4 diagonal thrust matching 06 #3!)
        ("CapeOff_Idle",     _tile_xy(673.6, 525.3), 112.0, s3_cfg, anim_idle,  0.04, 0.0),  # M22
        ("Classic_Dissolve", _tile_xy(672.6, 314.8),  92.0, s1_cfg, anim_idle,  0.04, 0.38), # M15
    ]

    # Contact AO & directional cast shadow materials inside /Game/Experiments/AliceModular/Materials (NEVER touches S08!)
    m_cs = mcu.begin_mat(
        UE_MATS, "M_Alice_BoardContactShadow", two_sided=False,
        blend_mode=u.BlendMode.BLEND_TRANSLUCENT, shading_model=u.MaterialShadingModel.MSM_UNLIT, skel=False,
    )
    if m_cs is not None:
        g_cs = mcu.MatGraph(m_cs)
        uv_cs = g_cs.uv(0, -480, 0)
        c_op = g_cs.custom("ContactAO", u.CustomMaterialOutputType.CMOT_FLOAT1, ("UV",),
                           "float r = length((UV - 0.5) * 2.0); return pow(saturate(1.0 - smoothstep(0.50, 0.98, r)), 1.15) * 0.90;", -220, 60)
        g_cs.conn(uv_cs, "", c_op, "UV")
        g_cs.prop(g_cs.vector("Col", (0.005, 0.006, 0.010, 1.0), -220, -100), "RGB", u.MaterialProperty.MP_EMISSIVE_COLOR)
        g_cs.prop(c_op, "", u.MaterialProperty.MP_OPACITY)
        u.MaterialEditingLibrary.recompile_material(m_cs)

    m_cast = mcu.begin_mat(
        UE_MATS, "M_Alice_BoardCastShadow", two_sided=False,
        blend_mode=u.BlendMode.BLEND_TRANSLUCENT, shading_model=u.MaterialShadingModel.MSM_UNLIT, skel=False,
    )
    if m_cast is not None:
        g_ct = mcu.MatGraph(m_cast)
        uv_ct = g_ct.uv(0, -480, 0)
        c_ct = g_ct.custom("CastAO", u.CustomMaterialOutputType.CMOT_FLOAT1, ("UV",),
                           "float r = length((UV - 0.5) * 2.0); return pow(saturate(1.0 - smoothstep(0.16, 1.0, r)), 1.45) * 0.60;", -220, 60)
        g_ct.conn(uv_ct, "", c_ct, "UV")
        g_ct.prop(g_ct.vector("Col", (0.008, 0.010, 0.018, 1.0), -220, -100), "RGB", u.MaterialProperty.MP_EMISSIVE_COLOR)
        g_ct.prop(c_ct, "", u.MaterialProperty.MP_OPACITY)
        u.MaterialEditingLibrary.recompile_material(m_cast)

    m_em_core = u.load_asset(f"{UE_MATS}/M_Alice_EmberCore")
    m_em_hot  = u.load_asset(f"{UE_MATS}/M_Alice_EmberHot")
    m_em_ash  = u.load_asset(f"{UE_MATS}/M_Alice_AshFlake")
    m_scorch  = u.load_asset(f"{UE_MATS}/M_Alice_PlinthScorch")
    m_boot_ao = u.load_asset(f"{UE_MATS}/M_Alice_BootContactAO")
    flake_sm  = u.load_asset(f"{UE_MESHES}/SM_Alice_EmberFlake") or cube_sm

    all_spawned = []
    hero_world_centers = {}
    for label, (wx, wy), yaw_deg, cfg_s, anim_a, atime, dis_val in placements:
        loc = u.Vector(wx, wy, Z_BASE)
        rot = u.Rotator(pitch=0.0, yaw=yaw_deg, roll=0.0)
        _, grp = mcu.spawn_modular_character(
            f"Board_{label}", loc, rot, body_sk, parts_sk, sm_meshes, cfg_s, anim_a, atime,
            sm_meshes["SM_Alice_Pedestal"], mi_ped,
        )
        if m_cs is not None:
            cs_a = u.EditorLevelLibrary.spawn_actor_from_class(u.StaticMeshActor, u.Vector(wx + 3.5, wy - 4.5, 0.24), u.Rotator(pitch=0.0, yaw=0.0, roll=0.0))
            cs_a.set_actor_label(f"Temp_ContactShadow_{label}")
            cs_a.static_mesh_component.set_static_mesh(plane_sm)
            cs_a.static_mesh_component.set_editor_property("cast_shadow", False)
            cs_a.set_actor_scale3d(u.Vector(1.06, 1.06, 1.0))
            cs_a.static_mesh_component.set_material(0, m_cs)
            all_spawned.append(cs_a)

            cast_a = u.EditorLevelLibrary.spawn_actor_from_class(u.StaticMeshActor, u.Vector(wx - 20.0, wy - 34.0, 0.20), u.Rotator(pitch=0.0, yaw=-118.0, roll=0.0))
            cast_a.set_actor_label(f"Temp_CastShadow_{label}")
            cast_a.static_mesh_component.set_static_mesh(plane_sm)
            cast_a.static_mesh_component.set_editor_property("cast_shadow", False)
            cast_a.set_actor_scale3d(u.Vector(1.38, 0.80, 1.0))
            cast_a.static_mesh_component.set_material(0, m_cast or m_cs)
            all_spawned.append(cast_a)

        grp[0].set_actor_scale3d(u.Vector(SCALE, SCALE, SCALE))
        grp[-1].set_actor_scale3d(u.Vector(SCALE, SCALE, SCALE))
        if m_boot_ao is not None and dis_val <= 0.0:
            ba_m = u.EditorLevelLibrary.spawn_actor_from_class(u.StaticMeshActor, u.Vector(wx, wy, Z_BASE + 0.18), u.Rotator(0, 0, 0))
            ba_m.set_actor_label(f"Temp_BoardBootAO_{label}")
            ba_m.static_mesh_component.set_static_mesh(plane_sm)
            ba_m.static_mesh_component.set_editor_property("cast_shadow", False)
            ba_m.set_actor_scale3d(u.Vector(0.36, 0.36, 1.0))
            ba_m.static_mesh_component.set_material(0, m_boot_ao)
            all_spawned.append(ba_m)
        for act_h in grp:
            lbl_h = str(act_h.get_actor_label())
            for comp_h in act_h.get_components_by_class(u.SkeletalMeshComponent):
                if any(k in lbl_h for k in ("EyeShell", "EyeEdge", "Eyelashes", "Eyebrows", "Teeth")):
                    comp_h.set_editor_property("cast_shadow", False)
                    try:
                        comp_h.set_editor_property("cast_dynamic_shadow", False)
                    except Exception:
                        pass

        if dis_val > 0.0:
            _set_cpd_on_group(grp, hit_tint=0.0, dissolve=dis_val, dissolve_style=1.0)
            if m_scorch is not None:
                sc_b = u.EditorLevelLibrary.spawn_actor_from_class(u.StaticMeshActor, u.Vector(wx, wy, Z_BASE + 0.35), u.Rotator(0, 0, 0))
                sc_b.set_actor_label("Temp_BoardPlinthScorch")
                sc_b.static_mesh_component.set_static_mesh(plane_sm)
                sc_b.static_mesh_component.set_editor_property("cast_shadow", False)
                sc_b.set_actor_scale3d(u.Vector(0.42, 0.42, 1.0))
                sc_b.static_mesh_component.set_material(0, m_scorch)
                all_spawned.append(sc_b)
            if m_em_hot is not None:
                rng_b = random.Random(77)
                for ie in range(88):
                    ae = rng_b.uniform(0.0, math.tau)
                    re = rng_b.uniform(8.0, 26.0)
                    ze = Z_BASE + rng_b.uniform(16.0, 68.0)
                    ea = u.EditorLevelLibrary.spawn_actor_from_class(
                        u.StaticMeshActor, u.Vector(wx + math.cos(ae) * re, wy + math.sin(ae) * re, ze),
                        u.Rotator(rng_b.uniform(0, 360), rng_b.uniform(0, 360), rng_b.uniform(0, 360)),
                    )
                    ea.set_actor_label(f"Temp_BoardEmber_{ie:02d}")
                    ea.static_mesh_component.set_static_mesh(flake_sm)
                    ea.static_mesh_component.set_editor_property("cast_shadow", False)
                    mod5 = ie % 5
                    if mod5 == 0 and m_em_core is not None:
                        ea.static_mesh_component.set_material(0, m_em_core)
                        se = rng_b.uniform(0.18, 0.36)
                    elif mod5 in (1, 2):
                        ea.static_mesh_component.set_material(0, m_em_hot)
                        se = rng_b.uniform(0.24, 0.48)
                    else:
                        ea.static_mesh_component.set_material(0, m_em_ash or m_em_hot)
                        se = rng_b.uniform(0.28, 0.56)
                    ea.set_actor_scale3d(u.Vector(se * rng_b.uniform(0.65, 1.45), se * rng_b.uniform(0.45, 1.15), se))
                    all_spawned.append(ea)

        all_spawned.extend(grp)
        hero_world_centers[label] = u.Vector(wx, wy, Z_BASE + 46.0)
        mcu.log(TAG, f"Spawned {label:18s} at ({wx:.1f}, {wy:.1f}, {Z_BASE:.1f}) yaw={yaw_deg} scale={SCALE} dissolve={dis_val}")

    # 5. Exact -55 deg pitch gameplay camera (1920x1080, FOV 38 deg)
    cam_tgt = u.Vector(0.0, 0.0, 24.0)
    dist_55 = 735.0
    pitch_rad = math.radians(55.0)
    cam_loc = u.Vector(0.0, cam_tgt.y + dist_55 * math.cos(pitch_rad), cam_tgt.z + dist_55 * math.sin(pitch_rad))
    cam_rot = u.MathLibrary.find_look_at_rotation(cam_loc, cam_tgt)
    fov_deg = 38.0
    W, H = 1920, 1080

    proj_pixels = {
        label: _project_world_to_pixel(wpt, cam_loc, cam_rot, fov_deg, W, H)
        for label, wpt in hero_world_centers.items()
    }
    meta = {
        "hero": "Alice",
        "level_read_only": "/Game/S08/Maps/S08Arena",
        "saved_level": False,
        "camera_loc": [round(cam_loc.x, 2), round(cam_loc.y, 2), round(cam_loc.z, 2)],
        "camera_tgt": [round(cam_tgt.x, 2), round(cam_tgt.y, 2), round(cam_tgt.z, 2)],
        "camera_pitch_deg": round(cam_rot.pitch, 2),
        "fov_deg": fov_deg,
        "resolution": [W, H],
        "miniature_scale": SCALE,
        "hero_pixels": proj_pixels,
    }
    mcu.log(TAG, f"Marmoreal 55-deg camera pitch={cam_rot.pitch:.2f} deg, projected pixels={proj_pixels}")

    shots = [
        {
            "name": "09_marmoreal_board_55deg_wide.png",
            "res": (W, H),
            "loc": (cam_loc.x, cam_loc.y, cam_loc.z),
            "tgt": (cam_tgt.x, cam_tgt.y, cam_tgt.z),
            "fov": fov_deg,
            "visible_groups": None,
        },
    ]

    # NEVER saves S08Arena! Capture & quit cleanly!
    mcu.UE5ShowcaseCaptureV2(world, shots, RENDER_DIR, META_PATH, meta, {"all": all_spawned})


if __name__ == "__main__":
    try:
        main()
    except Exception:
        u.log_error(traceback.format_exc())
        w = u.EditorLevelLibrary.get_editor_world()
        if w:
            u.SystemLibrary.execute_console_command(w, "QUIT_EDITOR")
