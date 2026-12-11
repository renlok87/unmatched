#!/usr/bin/env python3
"""Step 5: Strictly Read-Only Real Marmoreal 55-deg Gameplay Board Capture for Modular #09 Muhammad Ali
(ASSET-MUHAMMAD-ALI-001).

NEVER saves /Game/S08/Maps/S08Arena or any asset inside /Game/S08/!
Spawns 5 modular Muhammad Ali miniatures natively at z_base=0.0 (two-tier slate pedestal Z=[0, +21.0cm])
at exact Unmatched tabletop scale (ModularScale = 87.999 / 214.16 = 0.41090) on real Marmoreal and captures
art/experiments/muhammad-ali-modular/renders/06_marmoreal_board_55deg.png.
"""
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

UE_ROOT = "/Game/Experiments/MuhammadAliModular"
UE_MESHES = f"{UE_ROOT}/Meshes"
UE_ANIMS = f"{UE_ROOT}/Animations"
UE_MIS = f"{UE_ROOT}/Materials/Skins"
TAG = "ALI_MARMOREAL_RO"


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


def _skin_mats_load(pfx: str, show_hands: bool = False):
    mi_head = _load(f"{UE_MIS}/MI_Ali_Head_Shared")
    mi_body = _load(f"{UE_MIS}/MI_Ali_Body_Shared")
    mi_invis = _load(f"{UE_MIS}/MI_Ali_InvisibleMask")
    mi_eye = _load(f"{UE_MIS}/MI_Ali_Eye_Shared")
    mi_lash = _load(f"{UE_MIS}/MI_Ali_Eyelashes_Shared")
    mi_hs = _load(f"{UE_MIS}/MI_Ali_Hair_Strands_Shared")
    mi_hc = _load(f"{UE_MIS}/MI_Ali_Hair_ScalpCap_Shared")
    mi_hb = _load(f"{UE_MIS}/MI_Ali_Hair_Brows_Shared")
    mi_ey = _load(f"{UE_MIS}/MI_{pfx}_MetalEyelets")
    return {
        "Body":      [mi_head, mi_body, mi_body if show_hands else mi_invis, mi_invis, mi_eye, mi_invis, mi_lash],
        "Hair":      [mi_hs, mi_hc, mi_hb],
        "Trunks":    [_load(f"{UE_MIS}/MI_{pfx}_Trunks"), _load(f"{UE_MIS}/MI_{pfx}_TrunksStripe")],
        "Gloves":    [_load(f"{UE_MIS}/MI_{pfx}_GloveLeather"), _load(f"{UE_MIS}/MI_{pfx}_GlovePiping")],
        "Boots":     [_load(f"{UE_MIS}/MI_{pfx}_BootLeather"), _load(f"{UE_MIS}/MI_{pfx}_BootLacesSole"), mi_ey, _load(f"{UE_MIS}/MI_{pfx}_BootSole")],
        "Towel":     [_load(f"{UE_MIS}/MI_Skin2_Towel")],
        "HandWraps": [_load(f"{UE_MIS}/MI_Skin3_HandWraps")],
    }


def main():
    level_sub = u.get_editor_subsystem(u.LevelEditorSubsystem)
    if not level_sub.load_level("/Game/S08/Maps/S08Arena"):
        raise RuntimeError("Failed loading /Game/S08/Maps/S08Arena (read-only)!")
    world = u.EditorLevelLibrary.get_editor_world()
    mcu.log(TAG, f"Loaded S08Arena (READ-ONLY) world={world.get_name()}")

    plane_sm = _load("/Engine/BasicShapes/Plane.Plane")
    cube_sm = _load("/Engine/BasicShapes/Cube.Cube")
    mi_marm = _load("/Game/EnvMaps/Marmoreal/MI_Marmoreal_MapBoard")
    mi_ped_rim_s1 = _load(f"{UE_MIS}/MI_Skin1_PedestalRim")
    mi_ped_top_s1 = _load(f"{UE_MIS}/MI_Skin1_PedestalTop")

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

    # V39 BALANCED 55-DEG TABLETOP HERO LIGHTING (controlled key preserves satin fold depth + bright upward face catch eliminates dark shadowed faces beside King Arthur & Medusa!)
    key = u.EditorLevelLibrary.spawn_actor_from_class(
        u.DirectionalLight, u.Vector(0, 0, 500), u.Rotator(pitch=-24.0, yaw=-104.0, roll=0.0)
    )
    key.light_component.set_editor_property("intensity", 1.36)
    key.light_component.set_editor_property("light_color", u.Color(r=255, g=246, b=234, a=255))
    key.light_component.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    key.light_component.set_editor_property("cast_shadows", True)

    fill_face = u.EditorLevelLibrary.spawn_actor_from_class(
        u.DirectionalLight, u.Vector(0, 0, 500), u.Rotator(pitch=-4.0, yaw=-88.0, roll=0.0)
    )
    fill_face.set_actor_label("Temp_CameraFaceFill")
    fill_face.light_component.set_editor_property("intensity", 8.80)
    fill_face.light_component.set_editor_property("light_color", u.Color(r=255, g=246, b=234, a=255))
    fill_face.light_component.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    fill_face.light_component.set_editor_property("cast_shadows", False)
    fill_face.light_component.set_editor_property("specular_scale", 0.24)

    # V39 UPWARD-ANGLED FRONTAL FACE LIFT (keeps Ali's eyes/cheeks/brow clearly readable at 55-deg!)
    hero_low_fill = u.EditorLevelLibrary.spawn_actor_from_class(
        u.DirectionalLight, u.Vector(0, 0, 500), u.Rotator(pitch=+16.0, yaw=-90.0, roll=0.0)
    )
    hero_low_fill.set_actor_label("Temp_HeroLowFaceFill")
    hero_low_fill.light_component.set_editor_property("intensity", 12.40)
    hero_low_fill.light_component.set_editor_property("light_color", u.Color(r=255, g=246, b=234, a=255))
    hero_low_fill.light_component.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    hero_low_fill.light_component.set_editor_property("cast_shadows", False)
    hero_low_fill.light_component.set_editor_property("specular_scale", 0.18)

    bounce_marble = u.EditorLevelLibrary.spawn_actor_from_class(
        u.DirectionalLight, u.Vector(0, 0, 500), u.Rotator(pitch=+24.0, yaw=-90.0, roll=0.0)
    )
    bounce_marble.set_actor_label("Temp_MarbleGroundBounce")
    bounce_marble.light_component.set_editor_property("intensity", 5.20)
    bounce_marble.light_component.set_editor_property("light_color", u.Color(r=255, g=242, b=226, a=255))
    bounce_marble.light_component.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    bounce_marble.light_component.set_editor_property("cast_shadows", False)
    bounce_marble.light_component.set_editor_property("specular_scale", 0.14)

    sky = u.EditorLevelLibrary.spawn_actor_from_class(u.SkyLight, u.Vector(0, 0, 400), u.Rotator(pitch=0.0, yaw=0.0, roll=0.0))
    cube_ib = u.load_asset("/Engine/EditorMaterials/AssetViewer/EpicQuadPanorama_CC+EV1")
    if cube_ib is not None:
        sky.light_component.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
        sky.light_component.set_editor_property("cubemap", cube_ib)
        sky.light_component.set_editor_property("intensity", 1.55)
    else:
        sky.light_component.set_editor_property("source_type", u.SkyLightSourceType.SLS_CAPTURED_SCENE)
        sky.light_component.set_editor_property("intensity", 1.55)
    try:
        sky.light_component.set_lower_hemisphere_color(u.LinearColor(0.68, 0.62, 0.56, 1.0))
    except Exception:
        pass
    sky.light_component.set_editor_property("real_time_capture", False)

    rim = u.EditorLevelLibrary.spawn_actor_from_class(
        u.DirectionalLight, u.Vector(0, 0, 500), u.Rotator(pitch=-18.0, yaw=82.0, roll=0.0)
    )
    rim.light_component.set_editor_property("intensity", 2.85)
    rim.light_component.set_editor_property("light_color", u.Color(r=232, g=242, b=255, a=255))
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
    s.set_editor_property("auto_exposure_bias", 0.04)
    ppv.set_editor_property("settings", s)

    body_sk = _load(f"{UE_MESHES}/SK_MuhammadAli_Body")
    parts_sk = {
        k: _load(f"{UE_MESHES}/SK_MuhammadAli_{k}")
        for k in ("Hair", "Trunks", "Gloves", "Boots", "Towel", "HandWraps")
    }
    ped_sm = _load(f"{UE_MESHES}/SM_MuhammadAli_Pedestal")
    sm_meshes = {"SM_MuhammadAli_Pedestal": ped_sm}
    anim_idle = _load(f"{UE_ANIMS}/Anim_MuhammadAli_Idle")
    anim_lunge = _load(f"{UE_ANIMS}/Anim_MuhammadAli_LungeAttack")

    s1_cfg = {"id": "classic",        "hidden_parts": ["Towel", "HandWraps"], "props": [], "materials": _skin_mats_load("Skin1", show_hands=False)}
    s2_cfg = {"id": "rumble_gold",    "hidden_parts": ["HandWraps"],          "props": [], "materials": _skin_mats_load("Skin2", show_hands=False)}
    s3_cfg = {"id": "gym_5th_street", "hidden_parts": ["Gloves", "Towel"],    "props": [], "materials": _skin_mats_load("Skin3", show_hands=True)}

    ped_s1 = [mi_ped_rim_s1, mi_ped_top_s1]
    ped_s2 = [_load(f"{UE_MIS}/MI_Skin2_PedestalRim"), _load(f"{UE_MIS}/MI_Skin2_PedestalTop")]
    ped_s3 = [_load(f"{UE_MIS}/MI_Skin3_PedestalRim"), _load(f"{UE_MIS}/MI_Skin3_PedestalTop")]

    # Read exact live bounds_top_uu from Blender QA audit so Marmoreal tabletop scale is ALWAYS 100% synced!
    import json as _json
    _qa_p = EXP_ROOT / "work" / "blend_qa_audit.json"
    bounds_top = float(_json.loads(_qa_p.read_text(encoding="utf-8"))["bounds_top_uu"]) if _qa_p.is_file() else 212.80
    board_scale = 87.999 / bounds_top
    z_base = 0.0

    m_ao = mcu.begin_mat(f"{UE_ROOT}/Materials", "M_Board_ContactAO", two_sided=False, blend_mode=u.BlendMode.BLEND_TRANSLUCENT, shading_model=u.MaterialShadingModel.MSM_UNLIT)
    g_ao = mcu.MatGraph(m_ao)
    uv_ao = g_ao.uv(0, -400, 0)
    c_ao = g_ao.custom(
        "RadialContactAO", u.CustomMaterialOutputType.CMOT_FLOAT1, ("UV",),
        "float d = length((UV - float2(0.5, 0.5)) * 2.0); float tight = 1.0 - smoothstep(0.64, 0.88, d); float soft = 1.0 - smoothstep(0.46, 1.0, d); return saturate(tight * 0.62 + soft * 0.38) * 0.96;",
        -160, 0,
    )
    g_ao.conn(uv_ao, "", c_ao, "UV")
    g_ao.prop(g_ao.vector("ShadowCol", (0.008, 0.010, 0.014, 1.0), -160, -140), "RGB", u.MaterialProperty.MP_EMISSIVE_COLOR)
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
        sm = u.load_asset(mesh_path)
        if sm is None:
            mcu.log(TAG, f"WARN: Optional scale neighbor not found: {mesh_path}")
            return []
        # Spawn matching slim slate tabletop miniature base strictly in-memory so all 6 heroes share unified tabletop presentation!
        ped_h_board = 21.0 * board_scale
        a_nped = u.EditorLevelLibrary.spawn_actor_from_class(
            u.StaticMeshActor, u.Vector(xy[0], xy[1], z_base), u.Rotator(pitch=0.0, yaw=yaw_deg, roll=0.0)
        )
        a_nped.set_actor_label(f"{label}_BasePlinth")
        a_nped.static_mesh_component.set_static_mesh(ped_sm)
        a_nped.static_mesh_component.set_material(0, mi_ped_rim_s1)
        a_nped.static_mesh_component.set_material(1, mi_ped_top_s1)
        a_nped.set_actor_scale3d(u.Vector(board_scale, board_scale, board_scale))

        bb = sm.get_bounding_box()
        h_uu = max(1.0, float(bb.max.z - bb.min.z))
        # Fit figure cleanly onto top of matching base so total figure+plinth height == exact budget_uu (87.999 UU)!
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
        mcu.log(TAG, f"Spawned read-only scale neighbor {label} on matching tabletop base: raw_h={h_uu:.2f}cm -> sc={sc:.4f} (total {budget_uu:.1f} UU!)")
        return [a_nped, a, ao_n]

    # V25 6-NODE MARMOREAL LINEUP: 4 Muhammad Ali showcase figures (all 3 skins + Lunge VFX) FLANKED BY 2 SHIPPED UNMATCHED HEROES (King Arthur & Medusa) for direct 1:1 scale proof!
    g_n1 = _spawn_neighbor_hero_ro(
        "Neighbor_KingArthur_RO",
        "/Game/PipelineCandidates/KingArthur/HP2/king-arthur-h2-tripo-4f059621-tex8k-pbr-clean.king-arthur-h2-tripo-4f059621-tex8k-pbr-clean",
        (-112.0, 66.0), 15.0, budget_uu=87.999,
    )
    g1 = _spawn_board_unit("Board_Ali_Classic",    ( -56.0,  18.0),  86.0, s1_cfg, anim_idle,  0.625)
    g2 = _spawn_board_unit("Board_Ali_LungeF7",    (   4.0, -32.0), 124.0, s1_cfg, anim_lunge, 0.2917)
    # Attach V15 100% VOLUMETRIC 3D SHOCKWAVE DOME + TUBULAR WAKE + VELOCITY MICRO-SPARKS (ZERO crossed flat X/V planes at 55-deg!)
    m_cone_b = u.load_asset(f"{UE_ROOT}/Materials/M_MuhammadAli_ImpactConeVFX")
    m_smear_b = u.load_asset(f"{UE_ROOT}/Materials/M_MuhammadAli_PunchSmearVFX")
    m_sp_b = u.load_asset(f"{UE_ROOT}/Materials/M_MuhammadAli_EmberSpark")
    dome_sm_b = u.load_asset(f"{UE_MESHES}/SM_Ali_PunchShockDome")
    wake_sm_b = u.load_asset(f"{UE_MESHES}/SM_Ali_PunchArcWake")
    sphere_sm = u.load_asset("/Engine/BasicShapes/Sphere.Sphere")
    if m_cone_b is not None and dome_sm_b is not None:
        smc_lg = g2[0].skeletal_mesh_component
        p_hr_b = smc_lg.get_socket_location(u.Name("hand.R"))
        p_sh_b = smc_lg.get_socket_location(u.Name("upperarm_r"))
        pdir_b = (p_hr_b - p_sh_b)
        pdir_b = pdir_b.normal() if pdir_b.length() > 0.5 else u.Vector(-0.7, 0.7, 0.0)
        rot_b = u.MathLibrary.find_look_at_rotation(p_sh_b, p_hr_b)
        a_bc1 = u.EditorLevelLibrary.spawn_actor_from_class(
            u.StaticMeshActor,
            p_hr_b + pdir_b * 2.2,
            u.Rotator(pitch=rot_b.pitch - 90.0, yaw=rot_b.yaw, roll=0.0),
        )
        a_bc1.set_actor_label("Board_Lunge_ShockDomeOuter")
        a_bc1.static_mesh_component.set_static_mesh(dome_sm_b)
        a_bc1.static_mesh_component.set_material(0, m_cone_b)
        a_bc1.static_mesh_component.set_cast_shadow(False)
        a_bc1.set_actor_scale3d(u.Vector(0.32, 0.32, 0.33))
        g2.append(a_bc1)
        a_bc2 = u.EditorLevelLibrary.spawn_actor_from_class(
            u.StaticMeshActor,
            p_hr_b + pdir_b * 3.6,
            u.Rotator(pitch=rot_b.pitch - 90.0, yaw=rot_b.yaw, roll=42.0),
        )
        a_bc2.set_actor_label("Board_Lunge_ShockDomeInner")
        a_bc2.static_mesh_component.set_static_mesh(dome_sm_b)
        a_bc2.static_mesh_component.set_material(0, m_cone_b)
        a_bc2.static_mesh_component.set_cast_shadow(False)
        a_bc2.set_actor_scale3d(u.Vector(0.21, 0.21, 0.23))
        g2.append(a_bc2)
        if m_smear_b is not None and wake_sm_b is not None:
            a_bsm = u.EditorLevelLibrary.spawn_actor_from_class(
                u.StaticMeshActor,
                p_hr_b - pdir_b * 1.5,
                u.Rotator(pitch=rot_b.pitch - 90.0, yaw=rot_b.yaw, roll=15.0),
            )
            a_bsm.set_actor_label("Board_Lunge_VolumetricWake")
            a_bsm.static_mesh_component.set_static_mesh(wake_sm_b)
            a_bsm.static_mesh_component.set_material(0, m_smear_b)
            a_bsm.static_mesh_component.set_cast_shadow(False)
            a_bsm.set_actor_scale3d(u.Vector(0.39, 0.39, 0.41))
            g2.append(a_bsm)
        if m_sp_b is not None and sphere_sm is not None:
            import math as _mb
            for ki in range(12):
                ak = (2.0 * _mb.pi * ki) / 12.0
                rk = 4.5 + (ki % 3) * 3.0
                loc_k = u.Vector(
                    p_hr_b.x + pdir_b.x * (2.5 + (ki % 3) * 2.2) + _mb.cos(ak) * rk,
                    p_hr_b.y + pdir_b.y * (2.5 + (ki % 3) * 2.2) + _mb.sin(ak) * rk * 0.6,
                    p_hr_b.z + _mb.sin(ak) * rk,
                )
                vr_k = u.MathLibrary.find_look_at_rotation(p_hr_b - pdir_b * 6.0, loc_k)
                a_bk = u.EditorLevelLibrary.spawn_actor_from_class(u.StaticMeshActor, loc_k, vr_k)
                a_bk.set_actor_label(f"Board_Lunge_Spark_{ki:02d}")
                a_bk.static_mesh_component.set_static_mesh(sphere_sm)
                a_bk.static_mesh_component.set_material(0, m_sp_b)
                a_bk.static_mesh_component.set_cast_shadow(False)
                a_bk.set_actor_scale3d(u.Vector(0.016 + 0.006 * (ki % 3), 0.0014, 0.0014))
                g2.append(a_bk)
    g3 = _spawn_board_unit("Board_Ali_RumbleGold", (   4.0,  94.0),  92.0, s2_cfg, anim_idle,  0.625, ped_mats=ped_s2)
    g5 = _spawn_board_unit("Board_Ali_5thStGym",   (  62.0,  18.0),  96.0, s3_cfg, anim_idle,  0.625, ped_mats=ped_s3)
    g_n2 = _spawn_neighbor_hero_ro(
        "Neighbor_Medusa_RO",
        "/Game/PipelineCandidates/Medusa/HPLD/SM_Medusa_HP_Showcase.SM_Medusa_HP_Showcase",
        (118.0, 66.0), -18.0, budget_uu=87.999,
    )

    shots = [
        {
            "name": "06_marmoreal_board_55deg.png",
            "res": (1920, 1080),
            "loc": (4.0, 330.0, 392.0),
            "tgt": (4.0, 34.0, 28.0),
            "fov": 44.0,
            "visible_groups": None,
        }
    ]
    audit = {
        "hero": "MuhammadAli",
        "board": "Marmoreal",
        "board_scale": round(board_scale, 5),
        "scale_neighbors_ro": ["KingArthur", "Medusa"],
        "saved_s08_arena": False,
    }
    mcu.UE5ShowcaseCaptureV2(world, shots, RENDER_DIR, META_PATH, audit, {"all": g_n1 + g1 + g2 + g3 + g5 + g_n2})


if __name__ == "__main__":
    try:
        main()
    except Exception:
        u.log_error(traceback.format_exc())
        w = u.EditorLevelLibrary.get_editor_world()
        if w:
            u.SystemLibrary.execute_console_command(w, "QUIT_EDITOR")
        sys.exit(1)
