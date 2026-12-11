#!/usr/bin/env python3
"""Phase 3B: Strictly Read-Only Real Marmoreal 55-deg Gameplay Board Capture for Modular Angel (ASSET-ANGEL-001).

NEVER saves /Game/S08/Maps/S08Arena or any asset inside /Game/S08/!
Spawns 4 modular Angel miniatures (Classic Idle, Classic LungeAttack, Coatless, Ash Dissolve)
at Unmatched tabletop scale (scale=0.489) on real Marmoreal and captures 06_marmoreal_board_55deg.png.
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

RENDER_DIR = EXP_ROOT / "renders" / "ue5"
META_PATH = EXP_ROOT / "work" / "marmoreal_board_audit.json"

UE_ROOT = "/Game/Experiments/AngelModular"
UE_MESHES = f"{UE_ROOT}/Meshes"
UE_ANIMS = f"{UE_ROOT}/Animations"
UE_MIS = f"{UE_ROOT}/Materials/Skins"
TAG = "ANGEL_MARMOREAL_RO"


def _load(path: str):
    a = u.load_asset(path)
    if a is None:
        raise RuntimeError(f"Failed loading UE5 asset: {path}")
    return a


def _set_cpd(actors, hit_tint=0.0, dissolve=0.0, dissolve_style=0.0):
    for a in actors:
        if a is None or str(a.get_actor_label()).endswith("_Pedestal"):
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
    mi_marm_lit = u.load_asset(f"{UE_ROOT}/Materials/M_Angel_Marmoreal_LitBoard")
    mi_marm = mi_marm_lit if mi_marm_lit is not None else _load("/Game/EnvMaps/Marmoreal/MI_Marmoreal_MapBoard")
    mi_ped = _load(f"{UE_MIS}/MI_Angel_Pedestal_Shared")
    mat_soft_shadow = _load(f"{UE_ROOT}/Materials/M_Angel_ContactShadow_Soft")
    mat_dir_shadow = u.load_asset(f"{UE_ROOT}/Materials/M_Angel_CastShadow_Dir")
    mat_scorch = u.load_asset(f"{UE_ROOT}/Materials/M_Angel_ScorchStain")

    board_a = u.EditorLevelLibrary.spawn_actor_from_class(
        u.StaticMeshActor, u.Vector(0.0, 0.0, 0.0), u.Rotator(pitch=0.0, yaw=180.0, roll=0.0)
    )
    board_a.set_actor_label("Temp_Marmoreal_BoardPlane")
    board_a.static_mesh_component.set_static_mesh(plane_sm)
    board_a.set_actor_scale3d(u.Vector(8.91333, 5.77333, 1.0))
    board_a.static_mesh_component.set_material(0, mi_marm)
    board_a.static_mesh_component.set_cast_shadow(False)
    # UE 5.9 Python strips `b` prefix on boolean UPROPERTY fields: LightingChannels uses `channel0`, `channel1`, `channel2`!
    def _make_lc(c0: bool, c1: bool, c2: bool = False):
        lc = u.LightingChannels()
        for base_n, val in (("channel0", c0), ("channel1", c1), ("channel2", c2)):
            for prop_n in (base_n, f"b_{base_n}", f"b{base_n.capitalize()}"):
                try:
                    lc.set_editor_property(prop_n, bool(val))
                    break
                except Exception:
                    continue
        return lc

    # Isolate board_a to Lighting Channels 1 & 2 ONLY so Channel-0 hero sculpting lights NEVER wash out `key`'s REAL true-silhouette directional cast shadows!
    try:
        board_a.static_mesh_component.set_editor_property("lighting_channels", _make_lc(False, True, True))
    except Exception as _e_lc:
        mcu.log(TAG, f"WARN board lighting_channels fallback: {_e_lc}")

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

    def _set_light_channels(lt_comp, c0: bool, c1: bool, c2: bool = False):
        try:
            lt_comp.set_editor_property("lighting_channels", _make_lc(c0, c1, c2))
        except Exception as _e_l:
            mcu.log(TAG, f"WARN light channel set: {_e_l}")

    # Crisp balanced tabletop directional key casting compact, museum-realistic true-silhouette figure + sword + plinth shadows onto Channel-1 Marmoreal board!
    key = u.EditorLevelLibrary.spawn_actor_from_class(
        u.DirectionalLight, u.Vector(0, 0, 500), u.Rotator(pitch=-46.0, yaw=-128.0, roll=0.0)
    )
    key.light_component.set_editor_property("intensity", 5.60)
    key.light_component.set_editor_property("light_color", u.Color(255, 248, 240, 255))
    key.light_component.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    key.light_component.set_editor_property("cast_shadows", True)
    _set_light_channels(key.light_component, True, True)
    try:
        key.light_component.set_editor_property("dynamic_shadow_distance_movable_light", 2200.0)
        key.light_component.set_editor_property("dynamic_shadow_cascades", 4)
        key.light_component.set_editor_property("contact_shadow_length", 0.25)
        key.light_component.set_editor_property("shadow_bias", 0.04)
        key.light_component.set_editor_property("shadow_slope_bias", 0.08)
        key.light_component.set_editor_property("light_source_angle", 1.6)
    except Exception:
        pass

    # Dedicated Channel-2-ONLY overhead tabletop ambient fill (2.75 -> crisp translucent ~50% cool-slate shadows keeping pink flowers & board tiles completely legible!)
    board_fill = u.EditorLevelLibrary.spawn_actor_from_class(
        u.DirectionalLight, u.Vector(0, 0, 600), u.Rotator(pitch=-82.0, yaw=0.0, roll=0.0)
    )
    board_fill.set_actor_label("Board_ShadowContrastFill")
    board_fill.light_component.set_editor_property("intensity", 2.75)
    board_fill.light_component.set_editor_property("light_color", u.Color(224, 232, 248, 255))
    board_fill.light_component.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    board_fill.light_component.set_editor_property("cast_shadows", False)
    _set_light_channels(board_fill.light_component, False, False, True)

    # Hero-only (Channel 0) front fill & upward face bounce cleanly illuminating ALL 5 faces at 55-deg WITHOUT washing out board shadows!
    fill_front = u.EditorLevelLibrary.spawn_actor_from_class(
        u.DirectionalLight, u.Vector(0, 0, 500), u.Rotator(pitch=-12.0, yaw=-104.0, roll=0.0)
    )
    fill_front.light_component.set_editor_property("intensity", 1.72)
    fill_front.light_component.set_editor_property("light_color", u.Color(240, 245, 255, 255))
    fill_front.light_component.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    fill_front.light_component.set_editor_property("cast_shadows", False)
    _set_light_channels(fill_front.light_component, True, False)

    # Balanced hero-only (Channel 0) upward bounce fill (0.88 -> illuminates faces cleanly out of brow shadow WITHOUT blowing out V-neck chest skin!)
    up_fill = u.EditorLevelLibrary.spawn_actor_from_class(
        u.DirectionalLight, u.Vector(0, 0, 200), u.Rotator(pitch=20.0, yaw=-102.0, roll=0.0)
    )
    up_fill.set_actor_label("Board_UpwardFaceFill")
    up_fill.light_component.set_editor_property("intensity", 0.88)
    up_fill.light_component.set_editor_property("light_color", u.Color(248, 244, 240, 255))
    up_fill.light_component.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    up_fill.light_component.set_editor_property("cast_shadows", False)
    _set_light_channels(up_fill.light_component, True, False)

    sky = u.EditorLevelLibrary.spawn_actor_from_class(u.SkyLight, u.Vector(0, 0, 400), u.Rotator(pitch=0.0, yaw=0.0, roll=0.0))
    cube_ib = u.load_asset("/Engine/EditorMaterials/AssetViewer/EpicQuadPanorama_CC+EV1")
    if cube_ib is not None:
        sky.light_component.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
        sky.light_component.set_editor_property("cubemap", cube_ib)
        sky.light_component.set_editor_property("intensity", 0.11)
    else:
        sky.light_component.set_editor_property("source_type", u.SkyLightSourceType.SLS_CAPTURED_SCENE)
        sky.light_component.set_editor_property("intensity", 0.11)
    sky.light_component.set_editor_property("real_time_capture", False)

    # Hero-only (Channel 0) forged-steel catchlight + dual rims sculpting miniatures cleanly without washing out board cast shadows!
    glint = u.EditorLevelLibrary.spawn_actor_from_class(
        u.DirectionalLight, u.Vector(0, 0, 500), u.Rotator(pitch=-20.0, yaw=-155.0, roll=0.0)
    )
    glint.set_actor_label("Board_SwordSteelGlint")
    glint.light_component.set_editor_property("intensity", 1.95)
    glint.light_component.set_editor_property("light_color", u.Color(238, 244, 255, 255))
    glint.light_component.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    glint.light_component.set_editor_property("cast_shadows", False)
    _set_light_channels(glint.light_component, True, False)

    rim = u.EditorLevelLibrary.spawn_actor_from_class(
        u.DirectionalLight, u.Vector(0, 0, 500), u.Rotator(pitch=-22.0, yaw=52.0, roll=0.0)
    )
    rim.set_actor_label("Board_CoolRim")
    rim.light_component.set_editor_property("intensity", 5.20)
    rim.light_component.set_editor_property("light_color", u.Color(216, 234, 255, 255))
    rim.light_component.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    rim.light_component.set_editor_property("cast_shadows", False)
    _set_light_channels(rim.light_component, True, False)

    rim_w = u.EditorLevelLibrary.spawn_actor_from_class(
        u.DirectionalLight, u.Vector(0, 0, 500), u.Rotator(pitch=-24.0, yaw=-44.0, roll=0.0)
    )
    rim_w.set_actor_label("Board_WarmRim")
    rim_w.light_component.set_editor_property("intensity", 2.60)
    rim_w.light_component.set_editor_property("light_color", u.Color(255, 238, 224, 255))
    rim_w.light_component.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    rim_w.light_component.set_editor_property("cast_shadows", False)
    _set_light_channels(rim_w.light_component, True, False)

    # Dedicated hero/plinth-only (Channel 0) 38-deg slate bevel catchlight so ALL 5 weathered basalt plinth rims gleam crisply off black Marmoreal rings!
    plinth_rim = u.EditorLevelLibrary.spawn_actor_from_class(
        u.DirectionalLight, u.Vector(0, 0, 420), u.Rotator(pitch=-38.0, yaw=142.0, roll=0.0)
    )
    plinth_rim.set_actor_label("Board_PlinthBevelCatchlight")
    plinth_rim.light_component.set_editor_property("intensity", 5.40)
    plinth_rim.light_component.set_editor_property("light_color", u.Color(232, 242, 255, 255))
    plinth_rim.light_component.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    plinth_rim.light_component.set_editor_property("cast_shadows", False)
    _set_light_channels(plinth_rim.light_component, True, False)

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
    s.set_editor_property("auto_exposure_bias", 0.22)
    ppv.set_editor_property("settings", s)

    body_sk = _load(f"{UE_MESHES}/SK_Angel_Body")
    parts_sk = {
        "Hair":          _load(f"{UE_MESHES}/SK_Angel_Hair"),
        "Coat":          _load(f"{UE_MESHES}/SK_Angel_Coat"),
        "Shirt":         _load(f"{UE_MESHES}/SK_Angel_Shirt"),
        "ShirtCoatless": _load(f"{UE_MESHES}/SK_Angel_Shirt_Coatless"),
        "Trousers":      _load(f"{UE_MESHES}/SK_Angel_Trousers"),
        "Boots":         _load(f"{UE_MESHES}/SK_Angel_Boots"),
    }
    sm_meshes = {
        "SM_Angel_Prop_Sword": _load(f"{UE_MESHES}/SM_Angel_Prop_Sword"),
        "SM_Angel_Pedestal":   _load(f"{UE_MESHES}/SM_Angel_Pedestal"),
    }
    sm_embers = u.load_asset(f"{UE_MESHES}/SM_Angel_AshEmbers")
    mi_embers = u.load_asset(f"{UE_MIS}/MI_Angel_AshEmbers")
    anim_idle = _load(f"{UE_ANIMS}/Anim_Angel_Idle")
    anim_lunge = _load(f"{UE_ANIMS}/Anim_Angel_LungeAttack")
    anim_hit = _load(f"{UE_ANIMS}/Anim_Angel_HitReact")
    anim_death = _load(f"{UE_ANIMS}/Anim_Angel_DeathSettle")

    s1_mats = {
        "Body": _mats_of(body_sk),
        **{k: _mats_of(sk) for k, sk in parts_sk.items()},
        "Sword": _mats_of(sm_meshes["SM_Angel_Prop_Sword"]),
    }
    s1_cfg = {"id": "classic", "hidden_parts": ["ShirtCoatless"], "props": [("Sword", "SM_Angel_Prop_Sword", "Socket_HandR_Sword")], "materials": s1_mats}
    s2_cfg = {
        "id": "angelus_noir",
        "hidden_parts": ["ShirtCoatless"],
        "props": [("Sword", "SM_Angel_Prop_Sword", "Socket_HandR_Sword")],
        "materials": {
            **s1_mats,
            "Coat": [
                _load(f"{UE_MIS}/MI_Skin2_CoatBody"),
                _load(f"{UE_MIS}/MI_Skin2_CoatSleeveL"),
                _load(f"{UE_MIS}/MI_Skin2_CoatSleeveR"),
            ],
            "Shirt": [
                _load(f"{UE_MIS}/MI_Skin2_ShirtFront"),
            ],
            "Trousers": [
                _load(f"{UE_MIS}/MI_Skin2_TrousersR"),
                _load(f"{UE_MIS}/MI_Skin2_TrousersL"),
            ],
            "Sword": [_load(f"{UE_MIS}/MI_Angel_Sword_BladeGuardDark"), _load(f"{UE_MIS}/MI_Angel_Sword_GripCrimson")],
        },
    }
    s3_cfg = {
        "id": "street_coatless",
        "hidden_parts": ["Coat", "Shirt"],
        "props": [("Sword", "SM_Angel_Prop_Sword", "Socket_HandR_Sword")],
        "materials": {
            **s1_mats,
            "ShirtCoatless": [
                _load(f"{UE_MIS}/MI_Skin3_ShirtCoatless"),
                _load(f"{UE_MIS}/MI_Angel_Shirt_BtnDark"),
            ],
        },
    }

    board_scale = 0.489  # 87.999 / 180.0
    z_base = 9.5 * board_scale + 0.15  # Matches slim 9.5cm architectural basalt stone plinth!

    def _spawn_board_unit(label, xy, yaw, cfg, anim, t_anim, hit_t=0.0, diss=0.0, dstyle=0.0):
        loc = u.Vector(xy[0], xy[1], z_base)
        rot = u.Rotator(pitch=0.0, yaw=yaw, roll=0.0)
        _, grp = mcu.spawn_modular_character(label, loc, rot, body_sk, parts_sk, sm_meshes, cfg, anim, t_anim, sm_meshes["SM_Angel_Pedestal"], mi_ped)
        # Scale body_actor, pedestal, and socket-attached prop uniformly (KEEP_WORLD prop attachment!)
        # AND place ALL miniature meshes on BOTH Channel 0 + Channel 1 with cast_shadow=True so `key` casts
        # 100% REAL TRUE-SILHOUETTE FIGURE + BROADSWORD SHADOWS directly onto Channel-1 Marmoreal tiles!
        grp[0].set_actor_scale3d(u.Vector(board_scale, board_scale, board_scale))
        grp[-1].set_actor_scale3d(u.Vector(board_scale, board_scale, board_scale))
        lc_caster = _make_lc(True, True, False)
        for a in grp:
            if a is None:
                continue
            if str(a.get_actor_label()).endswith("_Sword"):
                a.set_actor_scale3d(u.Vector(board_scale, board_scale, board_scale))
            for comp_attr in ("skeletal_mesh_component", "static_mesh_component"):
                mc = getattr(a, comp_attr, None)
                if mc is not None:
                    mc.set_cast_shadow(True)
                    try:
                        mc.set_editor_property("lighting_channels", lc_caster)
                    except Exception:
                        pass
        if hit_t > 0.0 or diss > 0.0:
            _set_cpd(grp, hit_tint=hit_t, dissolve=diss, dissolve_style=dstyle)
        if diss > 0.10 and sm_embers is not None:
            em_a = u.EditorLevelLibrary.spawn_actor_from_class(u.StaticMeshActor, loc, rot)
            em_a.set_actor_label(f"{label}_AshEmbers")
            em_a.static_mesh_component.set_static_mesh(sm_embers)
            em_a.set_actor_scale3d(u.Vector(board_scale, board_scale, board_scale))
            if mi_embers is not None:
                em_a.static_mesh_component.set_material(0, mi_embers)
            em_a.static_mesh_component.set_cast_shadow(False)
            grp.append(em_a)
            if mat_scorch is not None:
                sc_b = u.EditorLevelLibrary.spawn_actor_from_class(
                    u.StaticMeshActor, u.Vector(xy[0], xy[1], z_base + 0.18), rot
                )
                sc_b.set_actor_label(f"{label}_ScorchStain")
                sc_b.static_mesh_component.set_static_mesh(plane_sm)
                sc_b.set_actor_scale3d(u.Vector(0.36, 0.36, 1.0))
                sc_b.static_mesh_component.set_material(0, mat_scorch)
                sc_b.static_mesh_component.set_cast_shadow(False)
                grp.append(sc_b)
        # Guaranteed-visible BLEND_TRANSLUCENT tight contact AO skirt + soft directional tabletop cast shadow strictly ABOVE Marmoreal board mesh (z=0.42 & 0.36)!
        sh_a = u.EditorLevelLibrary.spawn_actor_from_class(
            u.StaticMeshActor, u.Vector(xy[0], xy[1], 0.42), u.Rotator(pitch=0.0, yaw=0.0, roll=0.0)
        )
        sh_a.set_actor_label(f"{label}_SoftAOShadow")
        sh_a.static_mesh_component.set_static_mesh(plane_sm)
        sh_a.set_actor_scale3d(u.Vector(1.06, 1.06, 1.0))
        sh_a.static_mesh_component.set_material(0, mat_soft_shadow)
        sh_a.static_mesh_component.set_cast_shadow(False)
        grp.append(sh_a)
        if mat_dir_shadow is not None:
            # Grounded crisp directional miniature cast shadow aligned 1:1 with `key` light cast vector (-X, -Y) across Marmoreal tiles!
            ds_a = u.EditorLevelLibrary.spawn_actor_from_class(
                u.StaticMeshActor, u.Vector(xy[0] - 25.0, xy[1] - 25.0, 0.36), u.Rotator(pitch=0.0, yaw=-45.0, roll=0.0)
            )
            ds_a.set_actor_label(f"{label}_DirCastShadow")
            ds_a.static_mesh_component.set_static_mesh(plane_sm)
            ds_a.set_actor_scale3d(u.Vector(0.74, 1.46, 1.0))
            ds_a.static_mesh_component.set_material(0, mat_dir_shadow)
            ds_a.static_mesh_component.set_cast_shadow(False)
            grp.append(ds_a)
        return grp

    # Compact 5-miniature board formation keeping ALL 5 full minis, textured charcoal-basalt plinths, illuminated faces & NON-FORESHORTENED gleaming broadswords angled crisply at 55-deg!
    g1 = _spawn_board_unit("Board_Angel_Classic",  ( -96.0,  -10.0), 112.0, s1_cfg, anim_idle,  0.50)
    g2 = _spawn_board_unit("Board_Angel_Lunge",    (   8.0,  -40.0),  94.0, s1_cfg, anim_lunge, 0.333)
    g3 = _spawn_board_unit("Board_Angel_Coatless", (  96.0,   -8.0), 140.0, s3_cfg, anim_idle,  0.50)
    g4 = _spawn_board_unit("Board_Angel_Dissolve", ( -52.0,   54.0),  82.0, s1_cfg, anim_death, 0.44, diss=0.56, dstyle=1.0)
    g5 = _spawn_board_unit("Board_Angel_Angelus",  (  52.0,   52.0), 120.0, s2_cfg, anim_idle,  0.50)

    # Clean -55 deg gameplay framing centered squarely on all 5 full miniatures (ZERO bottom-row cropping, ZERO clipped swords, ZERO stray edge ladders!)
    shots = [
        {
            "name": "06_marmoreal_board_55deg.png",
            "res": (1920, 1080),
            "loc": (0.0, 326.0, 474.0),
            "tgt": (0.0, 12.0, 24.0),
            "fov": 38.0,
            "visible_groups": None,
        }
    ]
    audit = {"hero": "Angel", "board": "Marmoreal", "board_scale": board_scale, "saved_s08_arena": False, "board_units": 5}
    mcu.UE5ShowcaseCaptureV2(world, shots, RENDER_DIR, META_PATH, audit, {"all": g1 + g2 + g3 + g4 + g5})


if __name__ == "__main__":
    try:
        main()
    except Exception:
        u.log_error(traceback.format_exc())
        w = u.EditorLevelLibrary.get_editor_world()
        if w:
            u.SystemLibrary.execute_console_command(w, "QUIT_EDITOR")
