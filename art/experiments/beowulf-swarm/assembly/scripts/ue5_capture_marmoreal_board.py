#!/usr/bin/env python3
"""Read-Only Real Marmoreal 55-deg Board Capture for Modular Beowulf!

STRICTLY READ-ONLY on /Game/S08/Maps/S08Arena:
  - NEVER saves S08Arena.umap or any asset inside /Game/S08/!
  - Loads /Game/S08/Maps/S08Arena, mounts the real /Game/EnvMaps/Marmoreal/MI_Marmoreal_MapBoard
    surface (891.333 x 577.333 uu) with authentic marmoreal-night lighting (skyIntensity=3.0,
    directional key (-55, 30, 0), cool moon pool + warm garden lanterns), spawns 4 modular Beowulf
    miniatures on central Marmoreal tiles (M17, M18, M22, M15) at exact Unmatched tabletop scale
    (scale=0.526 -> pedestal radius 27.5 uu, height 100 uu), and captures:
      - 09_marmoreal_board_55deg_wide.png (1920x1080, exact -55 deg pitch gameplay camera)
      - marmoreal_board_meta.json (projected 2D pixel coordinates for exact 2x nearest-neighbor crops!)
"""
import json
import math
import sys
import traceback
from pathlib import Path

import unreal as u

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parents[4]
COMMON_DIR = REPO_ROOT / ".agents" / "skills" / "character-model-polish" / "scripts"
sys.path.insert(0, str(COMMON_DIR))

import modular_common_ue5 as mcu

ASM_DIR = REPO_ROOT / "art" / "experiments" / "beowulf-swarm" / "assembly"
RENDER_DIR = ASM_DIR / "renders" / "ue5"
META_PATH = ASM_DIR / "work_ue5" / "marmoreal_board_meta.json"

UE_ROOT = "/Game/Experiments/BeowulfModular"
UE_MESHES = f"{UE_ROOT}/Meshes"
UE_ANIMS = f"{UE_ROOT}/Animations"
UE_MIS = f"{UE_ROOT}/Materials/Skins"
TAG = "BEOWULF_MARMOREAL_RO"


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
    """Exact pinhole projection matching Unreal Engine SceneCapture2D horizontal FOV."""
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
    existing = [str(a.get_actor_label()) for a in u.EditorLevelLibrary.get_all_level_actors()]
    mcu.log(TAG, f"Loaded S08Arena (READ-ONLY) with {len(existing)} existing actors: {existing[:12]}")

    # 1. Mount real Marmoreal board surface (891.333 x 577.333 uu at Z=0) + dark stone tray surround!
    plane_sm = _load("/Engine/BasicShapes/Plane.Plane")
    cube_sm = _load("/Engine/BasicShapes/Cube.Cube")
    mi_marm = _load("/Game/EnvMaps/Marmoreal/MI_Marmoreal_MapBoard")

    # Board illustration plane (100x100 uu base -> 891.333 x 577.333 uu)
    # Note: BasicShapes/Plane U runs along +X, V along +Y; yaw=180 aligns painted North (-Y) with camera yaw=-90!
    board_a = u.EditorLevelLibrary.spawn_actor_from_class(
        u.StaticMeshActor, u.Vector(0.0, 0.0, 0.0), u.Rotator(pitch=0.0, yaw=180.0, roll=0.0)
    )
    board_a.set_actor_label("Temp_Marmoreal_BoardPlane")
    board_a.static_mesh_component.set_static_mesh(plane_sm)
    board_a.set_actor_scale3d(u.Vector(8.91333, 5.77333, 1.0))
    board_a.static_mesh_component.set_material(0, mi_marm)

    # Dark wooden/stone tray surround beneath the board (Z = -12..-0.4)
    tray_a = u.EditorLevelLibrary.spawn_actor_from_class(
        u.StaticMeshActor, u.Vector(0.0, 0.0, -50.4), u.Rotator(pitch=0.0, yaw=0.0, roll=0.0)
    )
    tray_a.set_actor_label("Temp_Marmoreal_Tray")
    tray_a.static_mesh_component.set_static_mesh(cube_sm)
    tray_a.set_actor_scale3d(u.Vector(9.6, 6.4, 1.0))
    mi_ped = _load(f"{UE_MIS}/MI_Beowulf_Pedestal_Obsidian")
    tray_a.static_mesh_component.set_material(0, mi_ped)

    # Also spawn wide dark backdrop floor so outer frame around Marmoreal tray reads as atmospheric night void
    void_a = u.EditorLevelLibrary.spawn_actor_from_class(
        u.StaticMeshActor, u.Vector(0.0, 0.0, -70.0), u.Rotator(pitch=0.0, yaw=0.0, roll=0.0)
    )
    void_a.set_actor_label("Temp_Marmoreal_NightTable")
    void_a.static_mesh_component.set_static_mesh(cube_sm)
    void_a.set_actor_scale3d(u.Vector(45.0, 45.0, 1.0))
    void_a.static_mesh_component.set_material(0, mi_ped)

    # 2. Calibrate authentic marmoreal-night lighting (S08ArtBoardProfiles.json: Key (-55, 30, 0), Sky=3.0, Moon Pool + Warm Lanterns)
    # Remove any default uncalibrated lights ONLY in memory (NEVER saved!)
    for a in list(u.EditorLevelLibrary.get_all_level_actors()):
        if isinstance(a, (u.DirectionalLight, u.SkyLight, u.PointLight, u.RectLight, u.PostProcessVolume)):
            a.destroy_actor()

    # Marmoreal-night directional moon key from front-3/4 (balanced soft key + bright sky bounce so faces, mail & broadsword read crisply at 55-deg!)
    key = u.EditorLevelLibrary.spawn_actor_from_class(
        u.DirectionalLight, u.Vector(0, 0, 500), u.Rotator(pitch=-42.0, yaw=-118.0, roll=0.0)
    )
    key.set_actor_label("Temp_MarmNight_Key")
    key.light_component.set_editor_property("intensity", 3.8)
    key.light_component.set_editor_property("light_color", u.Color(255, 246, 236, 255))
    key.light_component.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    key.light_component.set_editor_property("cast_shadows", True)

    sky = u.EditorLevelLibrary.spawn_actor_from_class(u.SkyLight, u.Vector(0, 0, 400), u.Rotator(pitch=0.0, yaw=0.0, roll=0.0))
    sky.set_actor_label("Temp_MarmNight_Sky")
    # V12 REAL STUDIO HDRI CUBEMAP IBL -> prevents metallic sword blades, steel chainmail & shield boss from reflecting pure black at 55-deg Marmoreal!
    cube_ib = _load("/Engine/EditorMaterials/AssetViewer/EpicQuadPanorama_CC+EV1")
    if cube_ib is not None:
        sky.light_component.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
        sky.light_component.set_editor_property("cubemap", cube_ib)
        sky.light_component.set_editor_property("intensity", 2.95)
    else:
        sky.light_component.set_editor_property("source_type", u.SkyLightSourceType.SLS_CAPTURED_SCENE)
        sky.light_component.set_editor_property("intensity", 3.2)
    sky.light_component.set_editor_property("real_time_capture", False)
    sky.light_component.set_editor_property("light_color", u.Color(245, 249, 255, 255))

    # V37 Side-angled overhead broad softbox catching steel sword blades WITHOUT reflecting white mirror glare off Beowulf's eyes/cheeks at 55 deg! Kills Opus P0-1 & Gemini P1-6!
    blade_box = u.EditorLevelLibrary.spawn_actor_from_class(
        u.RectLight, u.Vector(240, 130, 480), u.MathLibrary.find_look_at_rotation(u.Vector(240, 130, 480), u.Vector(0, 0, 40))
    )
    blade_box.set_actor_label("Temp_Marm_BladeCatchBox")
    blade_box.light_component.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    blade_box.light_component.set_editor_property("intensity_units", u.LightUnits.CANDELAS)
    blade_box.light_component.set_editor_property("intensity", 115.0)
    blade_box.light_component.set_editor_property("light_color", u.Color(248, 251, 255, 255))
    blade_box.light_component.set_editor_property("source_width", 520.0)
    blade_box.light_component.set_editor_property("source_height", 460.0)
    blade_box.light_component.set_editor_property("attenuation_radius", 1600.0)
    blade_box.light_component.set_editor_property("cast_shadows", False)

    # V41 LOWER-ANGLE FRONT STEEL BOUNCE SOFTBOX (`z=145 -> 35`) -> lifts WarKing's shadowed chainmail torso & skirt directly under the fur mantle shadow while keeping foreheads cool & natural! Fixes Opus P1-8 & Gemini P1-3!
    front_steel = u.EditorLevelLibrary.spawn_actor_from_class(
        u.RectLight, u.Vector(0, 440, 145), u.MathLibrary.find_look_at_rotation(u.Vector(0, 440, 145), u.Vector(0, 0, 35))
    )
    front_steel.set_actor_label("Temp_Marm_FrontSteelBounce")
    front_steel.light_component.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    front_steel.light_component.set_editor_property("intensity_units", u.LightUnits.CANDELAS)
    front_steel.light_component.set_editor_property("intensity", 138.0)
    front_steel.light_component.set_editor_property("light_color", u.Color(238, 246, 255, 255))
    front_steel.light_component.set_editor_property("source_width", 1100.0)
    front_steel.light_component.set_editor_property("source_height", 480.0)
    front_steel.light_component.set_editor_property("attenuation_radius", 1600.0)
    front_steel.light_component.set_editor_property("cast_shadows", False)

    # V30 Subtle shadowless cool-silver directional rim light giving crisp mail & cloak rim separation against the bright Marmoreal board (READ-ONLY memory actor, NEVER saved! Fixes Opus P1 #7!)
    rim_dir = u.EditorLevelLibrary.spawn_actor_from_class(
        u.DirectionalLight, u.Vector(0, 0, 500), u.Rotator(pitch=-26.0, yaw=52.0, roll=0.0)
    )
    rim_dir.set_actor_label("Temp_MarmNight_RimDir")
    rim_dir.light_component.set_editor_property("intensity", 1.35)
    rim_dir.light_component.set_editor_property("light_color", u.Color(232, 242, 255, 255))
    rim_dir.light_component.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    rim_dir.light_component.set_editor_property("cast_shadows", False)

    # V38.1 BALANCED MARMOREAL BOARD LIGHTING (chainmail rings & warm grizzly fur gleam clearly while faces stay warm ruddy skin with ZERO bright ivory blowout on 10!)
    for lname, loc, inten, col, rad in (
        ("Temp_Marm_MoonPool",      u.Vector(   0,   0, 380),  46.0, u.Color(232, 242, 255, 255), 1450.0),
        ("Temp_Marm_LanternW",      u.Vector(-320, 140, 180),  42.0, u.Color(255, 236, 204, 255),  980.0),
        ("Temp_Marm_LanternE",      u.Vector( 320,-140, 180),  42.0, u.Color(255, 236, 204, 255),  980.0),
        ("Temp_Marm_HeroAccent",    u.Vector( 190, 320, 145),  18.0, u.Color(255, 244, 234, 255), 1400.0),
        ("Temp_Marm_HeroFillL",     u.Vector(-220, 320, 145),  18.0, u.Color(244, 248, 255, 255), 1400.0),
        ("Temp_Marm_BackRim",       u.Vector(   0,-320, 220), 210.0, u.Color(238, 246, 255, 255), 1550.0),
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
    s.set_editor_property("auto_exposure_bias", 0.07)
    ppv.set_editor_property("settings", s)

    # 3. Load Beowulf modular assets & build Skin 1 (WarKing) + Skin 3 (BareChampion)
    body_sk = _load(f"{UE_MESHES}/SK_Beowulf_Body")
    parts_sk = {k: _load(f"{UE_MESHES}/SK_Beowulf_{k}") for k in (
        "Eye_L", "Eye_R", "EyeShell", "EyeEdge", "Eyelashes",
        "HairBare", "HairUnderHelm", "Helmet", "Armor", "Cloak", "CloakFurCards",
    )}
    sm_meshes = {
        "SM_Beowulf_Sword": _load(f"{UE_MESHES}/SM_Beowulf_Sword"),
        "SM_Beowulf_Shield": _load(f"{UE_MESHES}/SM_Beowulf_Shield"),
        "SM_Beowulf_Pedestal": _load(f"{UE_MESHES}/SM_Beowulf_Pedestal"),
    }
    anim_idle  = _load(f"{UE_ANIMS}/Anim_Beowulf_Idle")
    anim_lunge = _load(f"{UE_ANIMS}/Anim_Beowulf_LungeAttack")

    # Read Skin 1 materials directly from bound base assets (100% consistent with L_BeowulfModularShowcase!)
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
        "Sword": _mats_of(sm_meshes["SM_Beowulf_Sword"]),
        "Shield": _mats_of(sm_meshes["SM_Beowulf_Shield"]),
    }
    s1_cfg = {
        "id": "WarKing",
        "hidden_parts": ["HairBare"],
        "props": [("Sword", "SM_Beowulf_Sword", "Socket_HandR_Sword"), ("Shield", "SM_Beowulf_Shield", "Socket_HandL_Shield")],
        "materials": s1_mats,
    }
    s3_mats = dict(s1_mats)
    s3_mats["Body"] = [_load(f"{UE_MIS}/MI_Beowulf_Head_Skin"), _load(f"{UE_MIS}/MI_Beowulf_Body_BareChampion")]
    s3_cfg = {
        "id": "BareChampion",
        "hidden_parts": ["Helmet", "Cloak", "CloakFurCards", "HairUnderHelm"],
        "props": [("Sword", "SM_Beowulf_Sword", "Socket_HandR_Sword"), ("Shield", "SM_Beowulf_Shield", "Socket_HandL_Shield")],
        "materials": s3_mats,
    }

    # 4. Spawn 4 modular Beowulf miniatures on central Marmoreal tiles at authentic Unmatched tabletop scale (0.526)!
    # Pedestal bottom is at local Z = -16.0 cm -> scaled by 0.526 = -8.416 uu -> spawn Z = +8.45 uu puts base FLUSH on Z = 0!
    # With board plane yaw=180 and camera at (0, +480, +680) looking toward (0, +10, +25) (pitch = -55 deg, yaw = -90 deg):
    #   Pixel (px, py) on 1337x866 -> world X = -(px - 668.5) * 2/3, world Y = -(py - 433.0) * 2/3 (verify on render!)
    SCALE = 0.526
    Z_BASE = 16.0 * SCALE + 0.1

    def _tile_xy(px, py):
        # Plane rotated yaw=180: local +X -> world -X, local +Y -> world -Y
        return (-(px - 668.5) * (2.0 / 3.0), -(py - 433.0) * (2.0 / 3.0))

    # Central Marmoreal tiles M17, M18, M22, M15 (V33 heroic 3/4 yaws: M17=106, M22=118 -> round planked oak shield face clearly readable on BareChampion with BOTH legs 100% separated! Fixes Opus P1 #8!)
    placements = [
        ("WarKing_Idle",     _tile_xy(556.4, 435.7), 106.0, s1_cfg, anim_idle,  0.04, 0.0),  # M17
        ("WarKing_Lunge",    _tile_xy(790.6, 436.3), 108.0, s1_cfg, anim_lunge, 0.50, 0.0),  # M18
        ("BareChampion",     _tile_xy(673.6, 525.3), 118.0, s3_cfg, anim_idle,  0.04, 0.0),  # M22
        ("WarKing_Dissolve", _tile_xy(672.6, 314.8),  90.0, s1_cfg, anim_idle,  0.04, 0.34), # M15
    ]

    # Build soft translucent radial AO contact shadow disc material (in /Game/Experiments/BeowulfModular/, NEVER saves S08Arena!)
    m_cs = mcu.begin_mat(
        "/Game/Experiments/BeowulfModular/Materials", "M_Temp_BoardContactShadow",
        two_sided=False, blend_mode=u.BlendMode.BLEND_TRANSLUCENT,
        shading_model=u.MaterialShadingModel.MSM_UNLIT, skel=False,
    )
    if m_cs is not None:
        g_cs = mcu.MatGraph(m_cs)
        uv_cs = g_cs.uv(0, -480, 0)
        c_op = g_cs.custom("ContactAO", u.CustomMaterialOutputType.CMOT_FLOAT1, ("UV",),
                           "float r = length((UV - 0.5) * 2.0); return pow(saturate(1.0 - smoothstep(0.54, 0.98, r)), 1.15) * 0.92;", -220, 60)
        g_cs.conn(uv_cs, "", c_op, "UV")
        g_cs.prop(g_cs.vector("Col", (0.005, 0.006, 0.010, 1.0), -220, -100), "RGB", u.MaterialProperty.MP_EMISSIVE_COLOR)
        g_cs.prop(c_op, "", u.MaterialProperty.MP_OPACITY)
        u.MaterialEditingLibrary.recompile_material(m_cs)
    m_cast = mcu.begin_mat(
        "/Game/Experiments/BeowulfModular/Materials", "M_Temp_BoardCastShadow",
        two_sided=False, blend_mode=u.BlendMode.BLEND_TRANSLUCENT,
        shading_model=u.MaterialShadingModel.MSM_UNLIT, skel=False,
    )
    if m_cast is not None:
        g_ct = mcu.MatGraph(m_cast)
        uv_ct = g_ct.uv(0, -480, 0)
        c_ct = g_ct.custom("CastAO", u.CustomMaterialOutputType.CMOT_FLOAT1, ("UV",),
                           "float r = length((UV - 0.5) * 2.0); return pow(saturate(1.0 - smoothstep(0.16, 1.0, r)), 1.45) * 0.62;", -220, 60)
        g_ct.conn(uv_ct, "", c_ct, "UV")
        g_ct.prop(g_ct.vector("Col", (0.008, 0.010, 0.018, 1.0), -220, -100), "RGB", u.MaterialProperty.MP_EMISSIVE_COLOR)
        g_ct.prop(c_ct, "", u.MaterialProperty.MP_OPACITY)
        u.MaterialEditingLibrary.recompile_material(m_cast)
    m_em_core = u.load_asset("/Game/Experiments/BeowulfModular/Materials/M_V5_EmberCore")
    m_em_hot  = u.load_asset("/Game/Experiments/BeowulfModular/Materials/M_V5_EmberHot")
    m_em_ash  = u.load_asset("/Game/Experiments/BeowulfModular/Materials/M_V5_AshFlake")
    m_scorch  = u.load_asset("/Game/Experiments/BeowulfModular/Materials/M_V6_PlinthScorch")
    flake_sm  = u.load_asset(f"{UE_MESHES}/SM_Beowulf_EmberFlake") or cube_sm

    all_spawned = []
    hero_world_centers = {}
    for label, (wx, wy), yaw_deg, cfg_s, anim_a, atime, dis_val in placements:
        loc = u.Vector(wx, wy, Z_BASE)
        rot = u.Rotator(pitch=0.0, yaw=yaw_deg, roll=0.0)
        body_smc, grp = mcu.spawn_modular_character(
            f"Board_{label}", loc, rot, body_sk, parts_sk, sm_meshes, cfg_s, anim_a, atime,
            sm_meshes["SM_Beowulf_Pedestal"], mi_ped,
        )
        # V37 Dual Tabletop Shadow System: tight plinth contact AO + elongated soft directional cast shadow along key light direction (`yaw=-118`) -> grounds every miniature physically onto bright Marmoreal tiles! Fixes Opus P1-8 & Gemini P1-7!
        if m_cs is not None:
            cs_a = u.EditorLevelLibrary.spawn_actor_from_class(u.StaticMeshActor, u.Vector(wx + 4.0, wy - 5.0, 0.24), u.Rotator(0, 0, 0))
            cs_a.set_actor_label(f"Temp_ContactShadow_{label}")
            cs_a.static_mesh_component.set_static_mesh(plane_sm)
            cs_a.static_mesh_component.set_editor_property("cast_shadow", False)
            cs_a.set_actor_scale3d(u.Vector(1.16, 1.16, 1.0))
            cs_a.static_mesh_component.set_material(0, m_cs)
            all_spawned.append(cs_a)
            cast_a = u.EditorLevelLibrary.spawn_actor_from_class(u.StaticMeshActor, u.Vector(wx - 22.0, wy - 36.0, 0.20), u.Rotator(0, -118.0, 0))
            cast_a.set_actor_label(f"Temp_CastShadow_{label}")
            cast_a.static_mesh_component.set_static_mesh(plane_sm)
            cast_a.static_mesh_component.set_editor_property("cast_shadow", False)
            cast_a.set_actor_scale3d(u.Vector(1.48, 0.86, 1.0))
            cast_a.static_mesh_component.set_material(0, m_cast or m_cs)
            all_spawned.append(cast_a)
        # Scale root leader & pedestal cleanly to tabletop miniature scale (attached children inherit scale!)
        body_actor = grp[0]
        ped_actor = grp[-1]
        body_actor.set_actor_scale3d(u.Vector(SCALE, SCALE, SCALE))
        ped_actor.set_actor_scale3d(u.Vector(SCALE, SCALE, SCALE))
        for act_h in grp:
            lbl_h = str(act_h.get_actor_label())
            for comp_h in act_h.get_components_by_class(u.SkeletalMeshComponent):
                sk_h = None
                try:
                    sk_h = comp_h.get_editor_property("skeletal_mesh_asset")
                except Exception:
                    try:
                        sk_h = comp_h.get_editor_property("skeletal_mesh")
                    except Exception:
                        pass
                sname_h = str(sk_h.get_name()) if sk_h is not None else lbl_h
                if any(k in sname_h or k in lbl_h for k in ("EyeShell", "EyeEdge", "HairBare", "HairUnderHelm", "Eyelashes", "CloakFurCards")):
                    comp_h.set_editor_property("cast_shadow", False)
                    try:
                        comp_h.set_editor_property("cast_dynamic_shadow", False)
                    except Exception:
                        pass
        if dis_val > 0.0:
            _set_cpd_on_group(grp, hit_tint=0.0, dissolve=dis_val, dissolve_style=1.0)
            if m_em_hot is not None:
                import random
                rng_b = random.Random(77)
                for ie in range(88):
                    ae = rng_b.uniform(0.0, math.tau)
                    re = rng_b.uniform(9.0, 27.0)
                    # Rising fiery embers & dark ash flakes swirling visibly UP around burning hauberk/waist at 55 deg!
                    ze = Z_BASE + rng_b.uniform(18.0, 76.0)
                    ea = u.EditorLevelLibrary.spawn_actor_from_class(u.StaticMeshActor, u.Vector(wx + math.cos(ae) * re, wy + math.sin(ae) * re, ze), u.Rotator(rng_b.uniform(0,360), rng_b.uniform(0,360), rng_b.uniform(0,360)))
                    ea.set_actor_label(f"Temp_BoardEmber_{ie:02d}")
                    ea.static_mesh_component.set_static_mesh(flake_sm)
                    ea.static_mesh_component.set_editor_property("cast_shadow", False)
                    mod3 = ie % 5
                    if mod3 == 0 and m_em_core is not None:
                        ea.static_mesh_component.set_material(0, m_em_core)
                        se = rng_b.uniform(0.50, 0.95)
                    elif mod3 in (1, 2):
                        ea.static_mesh_component.set_material(0, m_em_hot)
                        se = rng_b.uniform(0.70, 1.30)
                    else:
                        ea.static_mesh_component.set_material(0, m_em_ash or m_em_hot)
                        se = rng_b.uniform(0.95, 1.65)
                    ea.set_actor_scale3d(u.Vector(se * rng_b.uniform(0.8, 1.4), se * rng_b.uniform(0.6, 1.2), se))
                    all_spawned.append(ea)
        all_spawned.extend(grp)
        # Visual center of the 100uu miniature for exact 2x crop framing (full head-to-pedestal!)
        hero_world_centers[label] = u.Vector(wx, wy, Z_BASE + 54.0)
        mcu.log(TAG, f"Spawned {label:16s} at ({wx:.1f}, {wy:.1f}, {Z_BASE:.1f}) yaw={yaw_deg} scale={SCALE} dissolve={dis_val}")

    # 5. Exact 55-deg Marmoreal gameplay camera (1920x1080, FOV 38 deg, pitch = -55 deg, K2 framing!)
    cam_tgt = u.Vector(0.0, 0.0, 26.0)
    dist_55 = 740.0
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
