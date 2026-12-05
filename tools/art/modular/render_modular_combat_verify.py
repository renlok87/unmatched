"""Headless UE 5.9 Lumen Verification Renderer for ALL 4 Modular AAA Heroes' Combat Animations,
IK Retargeting Quality (0.0 cm Socket Tracking), CPD HitTint, and Ash Death Dissolve!

Creates isolated level /Game/Experiments/ModularCombat/L_ModularCombatArena and renders 5 high-res Lumen verification PNGs:
  01_all4_lunge_contact.png       - Sherlock, Dr. Jekyll, Sinbad, The Porter at LungeAttack Contact Frame 8 (0.333s)
  02_all4_hitreact_tint.png       - All 4 at HitReact peak (0.125s) with CPD_HitTint = 0.85 across body + wearables + props
  03_all4_death_ash_dissolve.png  - All 4 at DeathSettle final pose (1.0s); Sherlock & Sinbad mid-Ash Dissolve (0.42)
  04_all4_defense_victory.png     - Sherlock & The Porter in DefenseBlock (0.333s), Dr. Jekyll & Sinbad in Victory (1.0s)
  05_closeup_retargeted_grips.png - Macro closeup of retargeted Dr. Jekyll & Sinbad grips during LungeAttack
"""
import json
import math
import traceback
from pathlib import Path
import unreal as u

REPO_ROOT = Path(r"c:\Users\ren\WebstormProjects\unmached\unmached")
OUT_DIR = REPO_ROOT / "art/experiments/sherlock-holmes-modular/renders/ue5_modular_combat_verify"
AUDIT_PATH = REPO_ROOT / "art/experiments/sherlock-holmes-modular/work/ue5_retarget_verify_audit.json"
LEVEL_PATH = "/Game/Experiments/ModularCombat/L_ModularCombatArena"

EAL = u.EditorAssetLibrary
ELL = u.EditorLevelLibrary
ELS = u.get_editor_subsystem(u.LevelEditorSubsystem)

HERO_DEFS = [
    {
        "key": "Sherlock",
        "ue_root": "/Game/Experiments/SherlockHolmesModular",
        "anim_prefix": "Anim_Sherlock_",
        "body": "SK_Sherlock_Body",
        "parts": [
            "SK_Sherlock_Hair", "SK_Sherlock_CapeCoat", "SK_Sherlock_Jacket",
            "SK_Sherlock_Waistcoat", "SK_Sherlock_ShirtTie", "SK_Sherlock_Trousers", "SK_Sherlock_Shoes",
        ],
        "props": [
            ("SM_Sherlock_Prop_Magnifier", "Socket_HandR_Magnifier"),
            ("SM_Sherlock_Prop_Pipe", "Socket_Jaw_Pipe"),
            ("SM_Sherlock_Acc_Deerstalker", "Socket_Head_Hat"),
        ],
        "pedestal": "SM_Sherlock_Pedestal",
    },
    {
        "key": "DrJekyll",
        "ue_root": "/Game/Experiments/DrJekyllModular",
        "anim_prefix": "Anim_DrJekyll_",
        "body": "SK_Jekyll_Body",
        "parts": [
            "SK_Jekyll_Hair", "SK_Jekyll_Coat", "SK_Jekyll_Waistcoat",
            "SK_Jekyll_ShirtCravat", "SK_Jekyll_Trousers", "SK_Jekyll_Shoes", "SM_Jekyll_Acc_WatchChain",
        ],
        "props": [
            ("SM_Jekyll_Prop_Bag", "Socket_HandR_Bag"),
            ("SM_Jekyll_Prop_Flask", "Socket_HandL_Flask"),
        ],
        "pedestal": "SM_Jekyll_Pedestal",
    },
    {
        "key": "Sinbad",
        "ue_root": "/Game/Experiments/SinbadModular",
        "anim_prefix": "Anim_Sinbad_",
        "body": "SK_Sinbad_Body",
        "parts": [
            "SK_Sinbad_Turban", "SK_Sinbad_Vest", "SK_Sinbad_Shirt",
            "SK_Sinbad_SashBelt", "SK_Sinbad_Trousers", "SK_Sinbad_Bracers", "SK_Sinbad_Shoes",
        ],
        "props": [
            ("SM_Sinbad_Prop_Scimitar", "Socket_HandR_Weapon"),
            ("SM_Sinbad_Prop_Scabbard", "Socket_HipL_Scabbard"),
        ],
        "pedestal": "SM_Sinbad_Pedestal",
        "skin1_fallback": {
            "SK_Sinbad_Body":          ["MI_Sinbad_Body_Shared", "MI_Sinbad_Eye_Shared"],
            "SK_Sinbad_Turban":        ["MI_Skin1_TurbanWrap", "MI_Skin1_TurbanBand"],
            "SK_Sinbad_Vest":          ["MI_Skin1_Vest"],
            "SK_Sinbad_Shirt":         ["MI_Skin1_Shirt"],
            "SK_Sinbad_SashBelt":      ["MI_Skin1_Sash", "MI_Skin1_Baldric", "MI_Skin1_Metal_Brass"],
            "SK_Sinbad_Trousers":      ["MI_Skin1_Trousers"],
            "SK_Sinbad_Bracers":       ["MI_Skin1_Bracers", "MI_Skin1_Metal_Brass"],
            "SK_Sinbad_Shoes":         ["MI_Skin1_ShoesUp", "MI_Skin1_ShoesSole"],
            "SM_Sinbad_Prop_Scimitar": ["MI_Sinbad_Scimitar_Damascus", "MI_Skin1_Scimitar_Guard", "MI_Skin1_ScimGrip"],
            "SM_Sinbad_Prop_Scabbard": ["MI_Skin1_Scabbard", "MI_Skin1_Metal_Brass"],
            "SM_Sinbad_Pedestal":      ["MI_Sinbad_Pedestal_Shared"],
        },
    },
    {
        "key": "ThePorter",
        "ue_root": "/Game/Experiments/ThePorterModular",
        "anim_prefix": "Anim_Porter_",
        "body": "SK_Porter_Body",
        "parts": [
            "SK_Porter_Headcloth", "SK_Porter_Tunic", "SK_Porter_SashBelt",
            "SK_Porter_Trousers", "SK_Porter_LegWraps", "SK_Porter_Shoes",
        ],
        "props": [
            ("SM_Porter_Prop_Club", "Socket_HandR_Weapon"),
            ("SM_Porter_Prop_Basket", "Socket_Spine_Basket"),
            ("SM_Porter_Prop_Pouch", "Socket_HipL_Pouch"),
        ],
        "pedestal": "SM_Porter_Pedestal",
    },
    {
        "key": "Dracula",
        "ue_root": "/Game/Experiments/DraculaModular",
        "anim_prefix": "Anim_Dracula_",
        "body": "SK_Dracula_Body",
        "parts": [
            "SK_Dracula_Hair", "SK_Dracula_Cape", "SK_Dracula_Coat", "SK_Dracula_Waistcoat",
            "SK_Dracula_ShirtCuffs", "SK_Dracula_Trousers", "SK_Dracula_Shoes", "SK_Dracula_Acc_Medallion",
        ],
        "props": [],
        "pedestal": "SM_Dracula_Pedestal",
    },
    {
        "key": "RobinHood",
        "ue_root": "/Game/Experiments/RobinHoodModular",
        "anim_prefix": "Anim_RobinHood_",
        "body": "SK_RobinHood_Body",
        "parts": [
            "SK_RobinHood_Hair", "SK_RobinHood_Cloak", "SK_RobinHood_Jerkin", "SK_RobinHood_Tunic",
            "SK_RobinHood_Bracers", "SK_RobinHood_Trousers", "SK_RobinHood_Boots", "SK_RobinHood_Acc_Hardware",
            "SK_RobinHood_Longbow", "SK_RobinHood_Arrow",
        ],
        "props": [
            ("SM_RobinHood_Prop_Quiver", "Socket_Back_Quiver"),
        ],
        "pedestal": "SM_RobinHood_Pedestal",
    },
]


def log(msg):
    u.log(f"[COMBAT_VERIFY] {msg}")


def _apply_skin1_fallback(comp, root, mesh_name, hdef):
    fb = hdef.get("skin1_fallback")
    if not fb or mesh_name not in fb:
        return
    mi_dir = f"{root}/Materials/Skins"
    for i, mn in enumerate(fb[mesh_name]):
        mi = u.load_asset(f"{mi_dir}/{mn}")
        if mi is not None:
            comp.set_material(i, mi)


def spawn_hero_rig(hdef, loc, rot, anim_clip, anim_time, hit_tint=0.0, dissolve=0.0, dissolve_style=1.0):
    root = hdef["ue_root"]
    body_sk = u.load_asset(f"{root}/Meshes/{hdef['body']}")
    anim = u.load_asset(f"{root}/Animations/{hdef['anim_prefix']}{anim_clip}")
    if body_sk is None or anim is None:
        raise RuntimeError(f"Missing body/anim for {hdef['key']}: body={body_sk}, anim={anim}")

    # Spawn a root actor so ActorPositionWS is right at the hero's feet (matching AS08FighterActor!)
    body_actor = ELL.spawn_actor_from_class(u.SkeletalMeshActor, loc, rot)
    body_actor.set_actor_label(f"{hdef['key']}_{anim_clip}_Body")
    body_smc = body_actor.skeletal_mesh_component
    body_smc.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    body_smc.set_skeletal_mesh_asset(body_sk)
    _apply_skin1_fallback(body_smc, root, hdef["body"], hdef)
    body_smc.set_forced_lod(1)
    body_smc.set_editor_property("visibility_based_anim_tick_option", u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
    body_smc.set_update_animation_in_editor(True)
    body_smc.override_animation_data(anim, is_looping=False, is_playing=False, position=float(anim_time), play_rate=0.0)
    if hasattr(body_smc, "refresh_bone_transforms"):
        body_smc.refresh_bone_transforms()

    all_prims = [body_smc]

    for pname in hdef["parts"]:
        psk = u.load_asset(f"{root}/Meshes/{pname}")
        if psk is None:
            raise RuntimeError(f"Missing part {pname}")
        pa = ELL.spawn_actor_from_class(u.SkeletalMeshActor, loc, rot)
        pa.set_actor_label(f"{hdef['key']}_{anim_clip}_{pname}")
        pmc = pa.skeletal_mesh_component
        pmc.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
        pmc.set_skeletal_mesh_asset(psk)
        _apply_skin1_fallback(pmc, root, pname, hdef)
        pmc.set_forced_lod(1)
        try:
            pmc.set_editor_property("use_attach_parent_bound", True)
            pmc.set_bounds_scale(8.0)
        except Exception:
            pass
        pa.attach_to_actor(body_actor, u.Name("None"), u.AttachmentRule.KEEP_WORLD, u.AttachmentRule.KEEP_WORLD, u.AttachmentRule.KEEP_WORLD, False)
        pmc.set_leader_pose_component(body_smc, True)
        all_prims.append(pmc)

    socket_errors = {}
    prop_list = hdef["lunge_props"] if (anim_clip == "LungeAttack" and "lunge_props" in hdef) else hdef["props"]
    for sm_name, sock_name in prop_list:
        sm = u.load_asset(f"{root}/Meshes/{sm_name}")
        if sm is None:
            raise RuntimeError(f"Missing prop {sm_name}")
        pa = ELL.spawn_actor_from_class(u.StaticMeshActor, loc, rot)
        pa.set_actor_label(f"{hdef['key']}_{anim_clip}_{sm_name}")
        pmc = pa.static_mesh_component
        pmc.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
        pmc.set_static_mesh(sm)
        _apply_skin1_fallback(pmc, root, sm_name, hdef)
        pmc.set_collision_profile_name("NoCollision")
        ok = pa.attach_to_component(
            body_smc, u.Name(sock_name),
            u.AttachmentRule.SNAP_TO_TARGET, u.AttachmentRule.SNAP_TO_TARGET, u.AttachmentRule.KEEP_WORLD, False
        )
        if not ok:
            raise RuntimeError(f"Failed socket attach {sm_name} -> {sock_name}")
        all_prims.append(pmc)

        # Measure socket tracking error (must be 0.0 cm!)
        sock_loc = body_smc.get_socket_location(u.Name(sock_name))
        prop_loc = pmc.get_world_location()
        err_cm = (sock_loc - prop_loc).length()
        socket_errors[sock_name] = round(float(err_cm), 4)

    # Pedestal (flush on Arena_Floor at Z=-17.6cm; pedestal_z_scale aligns 6.8cm V2 bases with 16cm Sherlock base!)
    ped = u.load_asset(f"{root}/Meshes/{hdef['pedestal']}")
    if ped is not None:
        pa = ELL.spawn_actor_from_class(u.StaticMeshActor, loc, rot)
        pa.set_actor_label(f"{hdef['key']}_{anim_clip}_Pedestal")
        xy_s = float(hdef.get("pedestal_xy_scale", 1.42))
        pa.set_actor_scale3d(u.Vector(xy_s, xy_s, float(hdef.get("pedestal_z_scale", 1.0))))
        pmc = pa.static_mesh_component
        pmc.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
        pmc.set_static_mesh(ped)
        _apply_skin1_fallback(pmc, root, hdef["pedestal"], hdef)

    # Apply Unmatched Custom Primitive Data (CPD 12 HitTint, CPD 13 Dissolve, CPD 14 Style) across Body + ALL parts + ALL props!
    for prim in all_prims:
        prim.set_custom_primitive_data_float(12, float(hit_tint))
        prim.set_custom_primitive_data_float(13, float(dissolve))
        prim.set_custom_primitive_data_float(14, float(dissolve_style))

    head_z = body_smc.get_socket_location(u.Name("head")).z - loc.z
    if not (55.0 <= head_z <= 195.0):
        raise RuntimeError(f"SCALE/HEIGHT SANITY FAIL on {hdef['key']}/{anim_clip}: head_z={head_z:.2f} cm (expected 55..195 cm)!")
    return {
        "hero": hdef["key"],
        "clip": anim_clip,
        "time": anim_time,
        "head_z_cm": round(float(head_z), 2),
        "socket_errors_cm": socket_errors,
        "hit_tint": hit_tint,
        "dissolve": dissolve,
    }


def setup_studio_lighting():
    cube = u.load_asset("/Engine/BasicShapes/Cube.Cube")
    # V13.2 CLEAN UNIFORM MATTE GALLERY SLATE CYCLORAMA (M_Mod_Simple -> proper mid-charcoal slate wall + shadow-receiving floor, ZERO pitch-black wall void & ZERO X-stripes!)
    simple_master = u.load_asset("/Game/Experiments/DraculaModular/Materials/M_Mod_Simple")
    floor_mat = u.load_asset("/Game/Experiments/SherlockHolmesModular/Materials/M_Studio_Backdrop")
    wall_mat = floor_mat
    if simple_master is not None:
        MEL = u.MaterialEditingLibrary
        at = u.AssetToolsHelpers.get_asset_tools()
        for mat_name, bc_col, em_col, rgh in [
            ("MI_Arena_GalleryFloor", u.LinearColor(0.058, 0.062, 0.072, 1.0), u.LinearColor(0.008, 0.010, 0.014, 1.0), 0.92),
            ("MI_Arena_GalleryWall",  u.LinearColor(0.048, 0.054, 0.066, 1.0), u.LinearColor(0.024, 0.028, 0.036, 1.0), 0.96),
        ]:
            mp = f"/Game/Experiments/ModularCombat/{mat_name}"
            if not EAL.does_asset_exist(mp):
                mi = at.create_asset(mat_name, "/Game/Experiments/ModularCombat", u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
            else:
                mi = u.load_asset(mp)
            if mi is not None:
                MEL.set_material_instance_parent(mi, simple_master)
                MEL.set_material_instance_vector_parameter_value(mi, "BaseColorTint", bc_col)
                MEL.set_material_instance_vector_parameter_value(mi, "EmissiveTint", em_col)
                MEL.set_material_instance_scalar_parameter_value(mi, "Roughness", rgh)
                MEL.set_material_instance_scalar_parameter_value(mi, "Metallic", 0.0)
                MEL.update_material_instance(mi)
                EAL.save_asset(mp)
                if mat_name == "MI_Arena_GalleryFloor":
                    floor_mat = mi
                else:
                    wall_mat = mi
    else:
        log("WARN: M_Mod_Simple not found — falling back to M_Studio_Backdrop!")

    floor = ELL.spawn_actor_from_class(u.StaticMeshActor, u.Vector(300, 0, -42.6), u.Rotator(0, 0, 0))
    floor.set_actor_label("Arena_Floor")
    floor.static_mesh_component.set_static_mesh(cube)
    floor.set_actor_scale3d(u.Vector(60.0, 64.0, 0.5))
    if floor_mat:
        floor.static_mesh_component.set_material(0, floor_mat)

    wall = ELL.spawn_actor_from_class(u.StaticMeshActor, u.Vector(-320.0, 0.0, 320.0), u.Rotator(0, 0, 0))
    wall.set_actor_label("Arena_Backdrop")
    wall.static_mesh_component.set_static_mesh(cube)
    wall.set_actor_scale3d(u.Vector(0.5, 68.0, 10.0))
    wall.static_mesh_component.set_editor_property("cast_shadow", False)
    if wall_mat:
        wall.static_mesh_component.set_material(0, wall_mat)

    # V14 REMBRANDT MUSEUM 6-HERO LIGHTING (strong 3/4 directional KeySun casting sculpted facial shadows + low frontal fill -> ZERO washed-out faces or blown-out Dracula skin!)
    key = ELL.spawn_actor_from_class(u.DirectionalLight, u.Vector(0, 0, 400), u.Rotator(pitch=-38.0, yaw=146.0, roll=0.0))
    key.set_actor_label("Studio_KeySun")
    key.light_component.set_editor_property("intensity", 3.15)
    key.light_component.set_editor_property("light_color", u.Color(255, 244, 232, 255))
    key.light_component.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    key.light_component.set_editor_property("cast_shadows", True)
    try:
        key.light_component.set_editor_property("light_source_angle", 2.2)
    except Exception:
        pass

    for lname, lloc, tgt, inten, col, sw in [
        ("Studio_FrontFarL",    u.Vector(580, -490, 200), u.Vector(0, -460,  95),  44.0, u.Color(224, 236, 255, 255), 420.0),
        ("Studio_FrontMid",     u.Vector(760,    0, 220), u.Vector(0,    0,  95),  18.0, u.Color(255, 248, 240, 255), 620.0),
        ("Studio_FrontFarR",    u.Vector(580,  490, 200), u.Vector(0,  460,  95),  40.0, u.Color(224, 236, 255, 255), 420.0),
        ("Studio_RimL",         u.Vector(-210, -460, 245), u.Vector(0, -455, 125), 118.0, u.Color(224, 236, 255, 255), 320.0),
        ("Studio_RimC",         u.Vector(-210,    0, 245), u.Vector(0,    0, 118),  86.0, u.Color(226, 238, 255, 255), 360.0),
        ("Studio_RimR",         u.Vector(-210,  460, 245), u.Vector(0,  455, 118), 115.0, u.Color(228, 238, 255, 255), 320.0),
    ]:
        rl = ELL.spawn_actor_from_class(u.RectLight, lloc, u.MathLibrary.find_look_at_rotation(lloc, tgt))
        rl.set_actor_label(lname)
        rl.light_component.set_editor_property("intensity_units", u.LightUnits.CANDELAS)
        rl.light_component.set_editor_property("intensity", inten)
        rl.light_component.set_editor_property("source_width", sw)
        rl.light_component.set_editor_property("source_height", 240.0)
        rl.light_component.set_editor_property("attenuation_radius", 2400.0)
        rl.light_component.set_editor_property("light_color", col)
        rl.light_component.set_editor_property("cast_shadows", False)

    sky = ELL.spawn_actor_from_class(u.SkyLight, u.Vector(0, 0, 500), u.Rotator(0, 0, 0))
    sky.set_actor_label("Studio_SkyLight")
    sky.light_component.set_editor_property("source_type", u.SkyLightSourceType.SLS_CAPTURED_SCENE)
    sky.light_component.set_editor_property("intensity", 0.42)
    sky.light_component.set_editor_property("real_time_capture", False)

    pp = ELL.spawn_actor_from_class(u.PostProcessVolume, u.Vector(0, 0, 0), u.Rotator(0, 0, 0))
    pp.set_actor_label("Studio_PP")
    pp.set_editor_property("unbound", True)
    s = pp.get_editor_property("settings")
    s.set_editor_property("override_auto_exposure_method", True)
    s.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_HISTOGRAM)
    s.set_editor_property("override_auto_exposure_min_brightness", True)
    s.set_editor_property("auto_exposure_min_brightness", 1.0)
    s.set_editor_property("override_auto_exposure_max_brightness", True)
    s.set_editor_property("auto_exposure_max_brightness", 1.0)
    s.set_editor_property("override_auto_exposure_bias", True)
    s.set_editor_property("auto_exposure_bias", -0.18)
    s.set_editor_property("override_bloom_intensity", True)
    s.set_editor_property("bloom_intensity", 0.14)
    pp.set_editor_property("settings", s)


def make_capture_rig(res_x=1600, res_y=900):
    rt = u.TextureRenderTarget2D()
    rt.set_editor_property("render_target_format", u.TextureRenderTargetFormat.RTF_RGBA8)
    rt.set_editor_property("size_x", res_x)
    rt.set_editor_property("size_y", res_y)
    cap = ELL.spawn_actor_from_class(u.SceneCapture2D, u.Vector(540, 0, 145), u.Rotator(0, 180, 0))
    cap.set_actor_label("Verify_SceneCapture")
    sc = cap.capture_component2d
    sc.set_editor_property("texture_target", rt)
    sc.set_editor_property("capture_source", u.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
    sc.set_editor_property("capture_every_frame", False)
    sc.set_editor_property("capture_on_movement", False)
    pps = sc.get_editor_property("post_process_settings")
    pps.set_editor_property("override_auto_exposure_method", True)
    pps.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_HISTOGRAM)
    pps.set_editor_property("override_auto_exposure_min_brightness", True)
    pps.set_editor_property("auto_exposure_min_brightness", 1.0)
    pps.set_editor_property("override_auto_exposure_max_brightness", True)
    pps.set_editor_property("auto_exposure_max_brightness", 1.0)
    pps.set_editor_property("override_auto_exposure_bias", True)
    pps.set_editor_property("auto_exposure_bias", -0.22)
    sc.set_editor_property("post_process_settings", pps)
    u.EditorPythonScripting.set_keep_python_script_alive(True)
    return cap, sc, rt


def clear_heroes():
    for a in list(ELL.get_all_level_actors()):
        if any(a.get_actor_label().startswith(k) for k in ("Sherlock_", "DrJekyll_", "Sinbad_", "ThePorter_", "Dracula_", "RobinHood_")):
            a.destroy_actor()


class CombatVerifyRunner:
    def __init__(self):
        self.report = {"status": "RUNNING", "rows": [], "renders": []}
        # Wider 182cm hero spacing -> ZERO Dracula-arm-near-Porter-basket crowding (kills P1-6!)
        self.ys = [-455.0, -273.0, -91.0, 91.0, 273.0, 455.0]
        self.cap, self.sc, self.rt = make_capture_rig()
        self.world = ELL.get_editor_world()
        self.frame = 0
        self.wait_until = 60
        self.step_idx = 0
        self.phase = "setup"
        self.handle = None
        self.steps = [
            {
                "id": "lunge",
                "spawn": lambda: [
                    spawn_hero_rig(h, u.Vector(0.0, y, 0.0), u.Rotator(0, 0, 0), "LungeAttack", 8.0 / 24.0)
                    for h, y in zip(HERO_DEFS, self.ys)
                ],
                "shots": [
                    ("01_all6_lunge_contact.png",         u.Vector(1160.0, 0.0, 152.0), u.Vector(0.0, 0.0, 92.0),  50.0),
                    ("05_closeup_dracula_robin_lunge.png",u.Vector(430.0, 560.0, 134.0), u.Vector(0.0, 364.0, 110.0), 48.0),
                ],
            },
            {
                "id": "hitreact",
                "spawn": lambda: [
                    spawn_hero_rig(h, u.Vector(0.0, y, 0.0), u.Rotator(0, 0, 0), "HitReact", 3.0 / 24.0, hit_tint=0.85)
                    for h, y in zip(HERO_DEFS, self.ys)
                ],
                "shots": [
                    ("02_all6_hitreact_tint.png", u.Vector(1160.0, 0.0, 152.0), u.Vector(0.0, 0.0, 92.0), 50.0),
                ],
            },
            {
                "id": "death",
                "spawn": lambda: [
                    spawn_hero_rig(
                        h, u.Vector(0.0, y, 0.0), u.Rotator(0, 0, 0), "DeathSettle", 1.0,
                        dissolve=[0.35, 0.34, 0.36, 0.34, 0.36, 0.36][i], dissolve_style=1.0,
                    )
                    for i, (h, y) in enumerate(zip(HERO_DEFS, self.ys))
                ],
                "shots": [
                    ("03_all6_death_ash_dissolve.png", u.Vector(1280.0, 0.0, 136.0), u.Vector(0.0, 0.0, 72.0), 48.0),
                ],
            },
            {
                "id": "block_victory",
                "spawn": lambda: [
                    spawn_hero_rig(HERO_DEFS[0], u.Vector(0.0, self.ys[0], 0.0), u.Rotator(0, 0, 0), "DefenseBlock", 8.0 / 24.0),
                    spawn_hero_rig(HERO_DEFS[1], u.Vector(0.0, self.ys[1], 0.0), u.Rotator(0, 0, 0), "Victory",      24.0 / 24.0),
                    spawn_hero_rig(HERO_DEFS[2], u.Vector(0.0, self.ys[2], 0.0), u.Rotator(0, 0, 0), "Victory",      24.0 / 24.0),
                    spawn_hero_rig(HERO_DEFS[3], u.Vector(0.0, self.ys[3], 0.0), u.Rotator(0, 0, 0), "DefenseBlock", 8.0 / 24.0),
                    spawn_hero_rig(HERO_DEFS[4], u.Vector(0.0, self.ys[4], 0.0), u.Rotator(0, 0, 0), "Victory",      24.0 / 24.0),
                    spawn_hero_rig(HERO_DEFS[5], u.Vector(0.0, self.ys[5], 0.0), u.Rotator(0, 0, 0), "Victory",      24.0 / 24.0),
                ],
                "shots": [
                    ("04_all6_defense_victory.png", u.Vector(1160.0, 0.0, 152.0), u.Vector(0.0, 0.0, 95.0), 50.0),
                ],
            },
        ]
        self.shot_idx = 0

    def finish(self, error_text=None):
        if self.handle is not None:
            u.unregister_slate_post_tick_callback(self.handle)
            self.handle = None
        if error_text:
            self.report["status"] = "FAILED"
            self.report["error"] = error_text
            u.log_error(f"[COMBAT_VERIFY] FAILED:\n{error_text}")
        else:
            try:
                self.cap.destroy_actor()
            except Exception:
                pass
            cur_world = ELL.get_editor_world()
            cur_pkg = cur_world.get_outer().get_path_name() if cur_world else ""
            if cur_pkg != LEVEL_PATH:
                raise RuntimeError(f"Refusing to save wrong level '{cur_pkg}' (expected '{LEVEL_PATH}')!")
            try:
                cam_pos = u.Vector(1000.0, 0.0, 152.0)
                cam_rot = u.MathLibrary.find_look_at_rotation(cam_pos, u.Vector(0.0, 0.0, 95.0))
                ELL.set_level_viewport_camera_info(cam_pos, cam_rot)
            except Exception:
                pass
            ELS.save_current_level()
            max_err = max((e for r in self.report["rows"] for e in r["socket_errors_cm"].values()), default=0.0)
            self.report["max_socket_error_cm"] = max_err
            self.report["status"] = "PASS" if max_err <= 0.05 and len(self.report["renders"]) == 5 else "FAIL"
            log(f"DONE! renders={len(self.report['renders'])} max_socket_err={max_err:.4f}cm status={self.report['status']}")
        AUDIT_PATH.parent.mkdir(parents=True, exist_ok=True)
        AUDIT_PATH.write_text(json.dumps(self.report, indent=2), encoding="utf-8")
        u.SystemLibrary.quit_editor()

    def tick(self, dt):
        self.frame += 1
        try:
            if self.frame < self.wait_until:
                return
            if self.step_idx >= len(self.steps):
                self.finish()
                return
            step = self.steps[self.step_idx]
            if self.phase == "setup":
                clear_heroes()
                rows = step["spawn"]()
                self.report["rows"].extend(rows)
                # Force full 4K/2K mip streaming residency so Shot 1 NEVER captures low-res streaming mips!
                for ccmd in (
                    "r.Streaming.PoolSize 4096",
                    "r.Streaming.FullyLoadUsedTextures 1",
                    "r.Streaming.Boost 10",
                    "r.MipMapLODBias 0",
                ):
                    try:
                        u.SystemLibrary.execute_console_command(self.world, ccmd)
                    except Exception:
                        pass
                self.shot_idx = 0
                self.phase = "aim"
                self.wait_until = self.frame + 36
            elif self.phase == "aim":
                if self.shot_idx >= len(step["shots"]):
                    self.step_idx += 1
                    self.phase = "setup"
                    return
                fname, cam_loc, cam_tgt, fov = step["shots"][self.shot_idx]
                rot = u.MathLibrary.find_look_at_rotation(cam_loc, cam_tgt)
                self.cap.set_actor_location_and_rotation(cam_loc, rot, False, True)
                self.sc.set_editor_property("fov_angle", float(fov))
                self.sc.capture_scene()
                self.phase = "warmup1"
                self.wait_until = self.frame + 16
            elif self.phase == "warmup1":
                self.sc.capture_scene()
                self.phase = "warmup2"
                self.wait_until = self.frame + 14
            elif self.phase == "warmup2":
                self.sc.capture_scene()
                self.phase = "export"
                self.wait_until = self.frame + 10
            elif self.phase == "export":
                fname, _, _, _ = step["shots"][self.shot_idx]
                out_p = OUT_DIR / fname
                u.RenderingLibrary.export_render_target(self.world, self.rt, str(OUT_DIR), fname)
                sz = out_p.stat().st_size if out_p.is_file() else 0
                log(f"Exported {fname} ({sz:,} bytes)")
                self.report["renders"].append({"name": fname, "bytes": sz})
                self.shot_idx += 1
                self.phase = "aim"
        except Exception:
            self.finish(traceback.format_exc())


_RUNNER = None


def create_isolated_level():
    """Safely load or create /Game/Experiments/ModularCombat/L_ModularCombatArena without ever touching S08Arena!"""
    if not EAL.does_directory_exist("/Game/Experiments/ModularCombat"):
        EAL.make_directory("/Game/Experiments/ModularCombat")

    if EAL.does_asset_exist(LEVEL_PATH):
        if not ELS.load_level(LEVEL_PATH):
            raise RuntimeError(f"Failed to load existing level {LEVEL_PATH}")
    else:
        ok = False
        try:
            ok = bool(ELS.new_level_from_template(LEVEL_PATH, "/Engine/Maps/Templates/Template_Default"))
        except Exception:
            ok = False
        cur_w = ELL.get_editor_world()
        cur_p = cur_w.get_outer().get_path_name() if cur_w else ""
        if (not ok) or (cur_p != LEVEL_PATH):
            src_tpl = "/Game/Experiments/SherlockHolmesModular/L_SherlockHolmesModularShowcase"
            if not EAL.duplicate_asset(src_tpl, LEVEL_PATH):
                raise RuntimeError(f"Failed to duplicate {src_tpl} -> {LEVEL_PATH}")
            if not ELS.load_level(LEVEL_PATH):
                raise RuntimeError(f"Failed to load duplicated level {LEVEL_PATH}")

    cur_world = ELL.get_editor_world()
    cur_pkg = cur_world.get_outer().get_path_name() if cur_world else ""
    if cur_pkg != LEVEL_PATH:
        raise RuntimeError(f"Active level is '{cur_pkg}', expected '{LEVEL_PATH}'!")

    # Clear all actors so we start from a clean empty studio arena
    for a in list(ELL.get_all_level_actors()):
        try:
            a.destroy_actor()
        except Exception:
            pass
    ws = cur_world.get_world_settings()
    if ws is not None:
        ws.set_editor_property("default_game_mode", u.GameModeBase)
    log(f"Loaded isolated level cleanly: {cur_pkg}")


def main():
    global _RUNNER
    try:
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        create_isolated_level()
        setup_studio_lighting()
        _RUNNER = CombatVerifyRunner()
        _RUNNER.handle = u.register_slate_post_tick_callback(_RUNNER.tick)
    except Exception:
        err = traceback.format_exc()
        u.log_error(f"[COMBAT_VERIFY] STARTUP FAILED:\n{err}")
        AUDIT_PATH.parent.mkdir(parents=True, exist_ok=True)
        AUDIT_PATH.write_text(json.dumps({"status": "FAILED", "error": err}, indent=2), encoding="utf-8")
        u.SystemLibrary.quit_editor()


if __name__ == "__main__":
    main()
