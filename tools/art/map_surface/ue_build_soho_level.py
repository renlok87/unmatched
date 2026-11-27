"""Reproducible Unreal Python assembly script for /Game/EnvMaps/Soho/L_Soho_FirstPass.

Reads Config/ArtBoards/S08ArtBoardProfiles.json (soho-authored / soho-night) and
Config/ArtBoards/EnvLayouts/soho.layout.json so the standalone assembly level mirrors
the live S08Arena runtime composition 1:1.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import unreal as u

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
PROFILES_PATH = REPO / "unreal/Unmatched/Config/ArtBoards/S08ArtBoardProfiles.json"
LAYOUT_PATH = REPO / "unreal/Unmatched/Config/ArtBoards/EnvLayouts/soho.layout.json"
LEVEL_PATH = "/Game/EnvMaps/Soho/L_Soho_FirstPass"

MAP_W = 1337.0 * (2.0 / 3.0)  # 891.3333
MAP_H = 866.0 * (2.0 / 3.0)   # 577.3333
FRAME_W = 24.0
HALF_X = MAP_W * 0.5
HALF_Y = MAP_H * 0.5


def hex_to_rgb_tuple(code: str) -> tuple[int, int, int]:
    c = code.lstrip("#")
    return int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)


def hex_to_linear_color(code: str) -> u.LinearColor:
    r, g, b = hex_to_rgb_tuple(code)
    return u.LinearColor(pow(r / 255.0, 2.2), pow(g / 255.0, 2.2), pow(b / 255.0, 2.2), 1.0)


def hex_to_srgb_color(code: str) -> u.Color:
    r, g, b = hex_to_rgb_tuple(code)
    return u.Color(b=b, g=g, r=r, a=255)


def linear_rgb(arr) -> u.LinearColor:
    return u.LinearColor(float(arr[0]), float(arr[1]), float(arr[2]), 1.0)


def ensure_preview_paste_mi(cp: dict) -> u.MaterialInstanceConstant:
    folder = "/Game/EnvMaps/Soho/ConceptPaste"
    name = "MI_Soho_ConceptPaste_Preview"
    path = f"{folder}/{name}"
    eal = u.EditorAssetLibrary
    mel = u.MaterialEditingLibrary
    parent = u.load_asset("/Game/EnvMaps/ConceptPaste/MI_ConceptPaste_Anim")
    if parent is None:
        parent = u.load_asset("/Game/EnvMaps/ConceptPaste/M_ConceptPaste")
    mi = u.load_asset(path) if eal.does_asset_exist(path) else None
    if mi is None:
        mi = u.AssetToolsHelpers.get_asset_tools().create_asset(
            name, folder, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew()
        )
    mel.set_material_instance_parent(mi, parent)

    cam = cp["camera"]
    pitch = math.radians(cam["pitch"])
    yaw = math.radians(cam["yaw"])
    fwd = (math.cos(pitch) * math.cos(yaw), math.cos(pitch) * math.sin(yaw), math.sin(pitch))
    right = (1.0, 0.0, 0.0)
    up = (0.0, -math.sin(-pitch), math.cos(-pitch))
    dist = float(cam["distanceUU"])
    pos = (-fwd[0] * dist, -fwd[1] * dist, -fwd[2] * dist)
    tan_h = math.tan(math.radians(cam["hfov"] * 0.5))
    tan_v = tan_h * cam["sizePx"][1] / cam["sizePx"][0]

    def v4(t):
        return u.LinearColor(float(t[0]), float(t[1]), float(t[2]), float(t[3]) if len(t) > 3 else 0.0)

    mel.set_material_instance_vector_parameter_value(mi, "CamPos", v4(pos))
    mel.set_material_instance_vector_parameter_value(mi, "CamRight", v4(right))
    mel.set_material_instance_vector_parameter_value(mi, "CamUp", v4(up))
    mel.set_material_instance_vector_parameter_value(mi, "CamForward", v4(fwd))
    mel.set_material_instance_vector_parameter_value(mi, "CamTan", v4((tan_h, tan_v, cam["sizePx"][0], cam["sizePx"][1])))
    mel.set_material_instance_vector_parameter_value(mi, "HRow0", v4((1, 0, 0, 0)))
    mel.set_material_instance_vector_parameter_value(mi, "HRow1", v4((0, 1, 0, 0)))
    mel.set_material_instance_vector_parameter_value(mi, "HRow2", v4((0, 0, 1, 0)))
    rb = cp["rectB"]
    mel.set_material_instance_vector_parameter_value(mi, "RectA", v4((0, 0, 1920, 1080)))
    mel.set_material_instance_vector_parameter_value(mi, "RectB", v4(rb))
    cut = cp["cut"]
    mel.set_material_instance_vector_parameter_value(
        mi, "Cut", v4((HALF_X + FRAME_W - cut["underFrameUU"], HALF_Y + FRAME_W - cut["underFrameUU"], cut["minZ"], 1.0))
    )
    grade = cp["grade"]
    mel.set_material_instance_scalar_parameter_value(mi, "UseA", 0.0)
    mel.set_material_instance_scalar_parameter_value(mi, "AlphaWeight", 1.0)
    mel.set_material_instance_scalar_parameter_value(mi, "OutsideKeep", 1.0 if cp.get("outside") == "clamp" else 0.0)
    mel.set_material_instance_scalar_parameter_value(mi, "GradeMode", 2.0)
    mel.set_material_instance_scalar_parameter_value(mi, "GainLinear", float(grade["gainLinear"]))
    mel.set_material_instance_scalar_parameter_value(mi, "EmissiveScale", float(grade["emissiveScale"]))
    mel.set_material_instance_scalar_parameter_value(mi, "Devignette", float(grade["devignette"]))
    mel.set_material_instance_vector_parameter_value(mi, "GradeScale", v4(grade["fitScale"]))
    fp = grade["fitPower"]
    mel.set_material_instance_vector_parameter_value(mi, "GradePow", v4((1.0 / fp[0], 1.0 / fp[1], 1.0 / fp[2], 0.0)))
    mel.set_material_instance_scalar_parameter_value(mi, "UseWater", 1.0)

    if cp.get("flow", {}).get("regions"):
        r0 = cp["flow"]["regions"][0]
        mel.set_material_instance_vector_parameter_value(mi, "FlowRect0", v4(r0["rectPx"]))
        mel.set_material_instance_vector_parameter_value(
            mi, "FlowVel0", v4((r0["velocityPx"][0], r0["velocityPx"][1], r0["ampPx"], 0.0))
        )

    plate_b = u.load_asset(cp["plateB"])
    water = u.load_asset(cp["waterMask"])
    anim_mask = u.load_asset(cp["anim"]["mask"])
    noise = u.load_asset("/Game/EnvMaps/ConceptPaste/T_ConceptPaste_Noise")
    if plate_b:
        mel.set_material_instance_texture_parameter_value(mi, "PlateA", plate_b)
        mel.set_material_instance_texture_parameter_value(mi, "PlateB", plate_b)
    if water:
        mel.set_material_instance_texture_parameter_value(mi, "Water", water)
    if anim_mask:
        mel.set_material_instance_texture_parameter_value(mi, "AnimMask", anim_mask)
    if noise:
        mel.set_material_instance_texture_parameter_value(mi, "MistNoise", noise)
    mist = cp["anim"]["mist"]
    mc = hex_to_srgb_color(mist["colorSrgb"])
    mel.set_material_instance_vector_parameter_value(
        mi, "MistColor", u.LinearColor(mc.r / 255.0, mc.g / 255.0, mc.b / 255.0, 1.0)
    )
    mel.set_material_instance_vector_parameter_value(
        mi, "MistParams", v4((mist["opacity"], mist["panPxPerS"][0], mist["panPxPerS"][1], mist["noisePx"]))
    )

    eal.save_loaded_asset(mi, False)
    return mi


def find_actor_by_label(label: str):
    sub = u.get_editor_subsystem(u.EditorActorSubsystem)
    for a in sub.get_all_level_actors():
        if a.get_actor_label() == label:
            return a
    return None


def spawn_mesh_actor(label: str, mesh_path: str, loc, yaw: float = 0.0, scale=(1.0, 1.0, 1.0),
                     material=None, cast_shadow: bool = True, folder: str = "Soho"):
    existing = find_actor_by_label(label)
    if existing:
        u.get_editor_subsystem(u.EditorActorSubsystem).destroy_actor(existing)
    mesh = u.load_asset(mesh_path)
    if not isinstance(mesh, u.StaticMesh):
        raise RuntimeError(f"Could not load StaticMesh {mesh_path}")
    sub = u.get_editor_subsystem(u.EditorActorSubsystem)
    actor = sub.spawn_actor_from_class(u.StaticMeshActor, u.Vector(*loc), u.Rotator(roll=0.0, pitch=0.0, yaw=yaw))
    actor.set_actor_label(label)
    actor.set_folder_path(folder)
    actor.set_actor_scale3d(u.Vector(*scale))
    smc = actor.static_mesh_component
    smc.set_static_mesh(mesh)
    smc.set_cast_shadow(cast_shadow)
    if material is not None:
        for i in range(max(1, smc.get_num_materials())):
            smc.set_material(i, material)
    return actor


def spawn_point_light(label: str, loc, color_linear: u.LinearColor, intensity_cd: float, radius: float,
                      folder: str = "Soho/Lighting"):
    existing = find_actor_by_label(label)
    if existing:
        u.get_editor_subsystem(u.EditorActorSubsystem).destroy_actor(existing)
    sub = u.get_editor_subsystem(u.EditorActorSubsystem)
    actor = sub.spawn_actor_from_class(u.PointLight, u.Vector(*loc), u.Rotator(0, 0, 0))
    actor.set_actor_label(label)
    actor.set_folder_path(folder)
    plc = actor.point_light_component
    plc.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    plc.set_intensity_units(u.LightUnits.CANDELAS)
    plc.set_intensity(float(intensity_cd))
    plc.set_attenuation_radius(float(radius))
    plc.set_light_color(color_linear, True)
    plc.set_cast_shadows(False)
    return actor


def spawn_niagara(label: str, sys_path: str, loc, yaw: float, scale: float, folder: str = "Soho/FX"):
    existing = find_actor_by_label(label)
    if existing:
        u.get_editor_subsystem(u.EditorActorSubsystem).destroy_actor(existing)
    ns = u.load_asset(sys_path)
    if ns is None:
        raise RuntimeError(f"Missing NiagaraSystem {sys_path}")
    sub = u.get_editor_subsystem(u.EditorActorSubsystem)
    actor = sub.spawn_actor_from_class(u.NiagaraActor, u.Vector(*loc), u.Rotator(roll=0.0, pitch=0.0, yaw=yaw))
    actor.set_actor_label(label)
    actor.set_folder_path(folder)
    actor.set_actor_scale3d(u.Vector(scale, scale, scale))
    nc = actor.niagara_component
    nc.set_asset(ns)
    nc.set_auto_activate(True)
    return actor


def build_level(keep_existing_labels: set[str] | None = None, target_level: str = LEVEL_PATH):
    keep_existing_labels = keep_existing_labels or set()
    profiles = json.loads(PROFILES_PATH.read_text(encoding="utf-8"))
    layout = json.loads(LAYOUT_PATH.read_text(encoding="utf-8"))
    board = next(b for b in profiles["boards"] if b["id"] == "soho-authored")
    light_prof = profiles["lightProfiles"][board["light"]]
    cp = board["conceptPaste"]

    actors_summary = []

    # 1. Soho board surface plane (891.333 x 577.333 UU at Z=0, matching S08MapPlaneTransform)
    mi_board = u.load_asset(board["mapImage"]["materialInstance"])
    a_board = spawn_mesh_actor(
        "Soho_MapBoard_Plane", "/Engine/BasicShapes/Plane",
        (0.0, 0.0, 0.0), yaw=0.0, scale=(MAP_W / 100.0, MAP_H / 100.0, 1.0),
        material=mi_board, cast_shadow=False, folder="Soho/Board",
    )
    actors_summary.append({"label": a_board.get_actor_label(), "class": "StaticMeshActor", "role": "map-surface"})

    # 2. Board wooden frame bars (24 UU around the painted map)
    m_frame = u.load_asset("/Game/EnvMaps/M_MapFrameWood")
    frame_bars = [
        ("Soho_Frame_North", (0.0, -(HALF_Y + FRAME_W * 0.5), -2.0), ((MAP_W + 2 * FRAME_W) / 100.0, FRAME_W / 100.0, 0.08)),
        ("Soho_Frame_South", (0.0, +(HALF_Y + FRAME_W * 0.5), -2.0), ((MAP_W + 2 * FRAME_W) / 100.0, FRAME_W / 100.0, 0.08)),
        ("Soho_Frame_West", (-(HALF_X + FRAME_W * 0.5), 0.0, -2.0), (FRAME_W / 100.0, MAP_H / 100.0, 0.08)),
        ("Soho_Frame_East", (+(HALF_X + FRAME_W * 0.5), 0.0, -2.0), (FRAME_W / 100.0, MAP_H / 100.0, 0.08)),
    ]
    for lbl, loc, sc in frame_bars:
        a = spawn_mesh_actor(lbl, "/Engine/BasicShapes/Cube", loc, 0.0, sc, material=m_frame, cast_shadow=True, folder="Soho/Board")
        actors_summary.append({"label": a.get_actor_label(), "class": "StaticMeshActor", "role": "board-frame"})

    # 3. ConceptPaste painted surround sheet with configured preview MI
    mi_cp = ensure_preview_paste_mi(cp)
    a_sheet = spawn_mesh_actor(
        "Soho_ConceptPaste_Sheet", cp["sheetMesh"],
        (0.0, 0.0, 0.0), yaw=0.0, scale=(1.0, 1.0, 1.0),
        material=mi_cp, cast_shadow=False, folder="Soho/Backdrop",
    )
    actors_summary.append({"label": a_sheet.get_actor_label(), "class": "StaticMeshActor", "role": "concept-paste-backdrop"})

    # 4. Props from EnvLayouts/soho.layout.json
    prop_lookup = {}
    for p in layout["props"]:
        prop_lookup[p["id"]] = p
        lbl = f"SohoProp_{p['id']}"
        if lbl in keep_existing_labels and find_actor_by_label(lbl) is not None:
            actors_summary.append({"label": lbl, "class": "StaticMeshActor", "role": "env-prop-mcp-direct"})
            continue
        sc = float(p.get("scale", 1.0))
        a = spawn_mesh_actor(
            lbl, p["mesh"], tuple(p["loc"]), yaw=float(p.get("yawDeg", 0.0)),
            scale=(sc, sc, sc), cast_shadow=bool(p.get("castShadow", True)), folder="Soho/Props",
        )
        actors_summary.append({"label": a.get_actor_label(), "class": "StaticMeshActor", "role": "env-prop"})

    # 5. Lighting: Directional key, SkyLight, ExponentialHeightFog, PostProcessVolume (EV100 2.05), cool moon point + 5 Soho lights
    sub = u.get_editor_subsystem(u.EditorActorSubsystem)

    # Directional Key
    d_spec = light_prof["directional"]
    if find_actor_by_label("Soho_Key_DirectionalLight"):
        sub.destroy_actor(find_actor_by_label("Soho_Key_DirectionalLight"))
    a_dir = sub.spawn_actor_from_class(
        u.DirectionalLight, u.Vector(*d_spec["posUU"]),
        u.Rotator(roll=float(d_spec["rotation"][2]), pitch=float(d_spec["rotation"][0]), yaw=float(d_spec["rotation"][1]))
    )
    a_dir.set_actor_label("Soho_Key_DirectionalLight")
    a_dir.set_folder_path("Soho/Lighting")
    dlc = a_dir.light_component
    dlc.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    dlc.set_intensity(float(d_spec["intensity"]))
    dlc.set_light_color(linear_rgb(d_spec["colorLinear"]), True)
    dlc.set_cast_shadows(True)
    actors_summary.append({"label": a_dir.get_actor_label(), "class": "DirectionalLight", "role": "moon-key"})

    # SkyLight
    sky_spec = light_prof["sky"]
    if find_actor_by_label("Soho_SkyLight"):
        sub.destroy_actor(find_actor_by_label("Soho_SkyLight"))
    a_sky = sub.spawn_actor_from_class(u.SkyLight, u.Vector(0, 0, 500), u.Rotator(0, 0, 0))
    a_sky.set_actor_label("Soho_SkyLight")
    a_sky.set_folder_path("Soho/Lighting")
    slc = a_sky.light_component
    slc.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    slc.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    cube = u.load_asset(sky_spec["cubemap"])
    if cube:
        slc.set_cubemap(cube)
    slc.set_intensity(float(sky_spec["intensity"]))
    slc.set_light_color(linear_rgb(sky_spec["colorLinear"]))
    slc.set_editor_property("lower_hemisphere_is_black", False)
    actors_summary.append({"label": a_sky.get_actor_label(), "class": "SkyLight", "role": "ambient-sky"})

    # ExponentialHeightFog
    fog_spec = light_prof["fog"]
    if find_actor_by_label("Soho_NightFog"):
        sub.destroy_actor(find_actor_by_label("Soho_NightFog"))
    a_fog = sub.spawn_actor_from_class(u.ExponentialHeightFog, u.Vector(0, 0, fog_spec["heightZ"]), u.Rotator(0, 0, 0))
    a_fog.set_actor_label("Soho_NightFog")
    a_fog.set_folder_path("Soho/Lighting")
    fc = a_fog.component
    fc.set_fog_density(float(fog_spec["density"]))
    fc.set_fog_height_falloff(float(fog_spec["heightFalloff"]))
    fc.set_start_distance(float(fog_spec["startDistanceUU"]))
    fc.set_fog_cutoff_distance(float(fog_spec["endDistanceUU"]))
    fc.set_fog_max_opacity(float(fog_spec["maxOpacity"]))
    fc.set_fog_inscattering_color(linear_rgb(fog_spec["colorLinear"]))
    actors_summary.append({"label": a_fog.get_actor_label(), "class": "ExponentialHeightFog", "role": "night-haze"})

    # PostProcessVolume (fixed EV100 2.05)
    exp_spec = light_prof["exposure"]
    if find_actor_by_label("Soho_Exposure_PPV"):
        sub.destroy_actor(find_actor_by_label("Soho_Exposure_PPV"))
    a_ppv = sub.spawn_actor_from_class(u.PostProcessVolume, u.Vector(0, 0, 0), u.Rotator(0, 0, 0))
    a_ppv.set_actor_label("Soho_Exposure_PPV")
    a_ppv.set_folder_path("Soho/Lighting")
    a_ppv.set_editor_property("unbound", True)
    s = a_ppv.get_editor_property("settings")
    s.set_editor_property("override_auto_exposure_method", True)
    s.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_HISTOGRAM)
    s.set_editor_property("override_auto_exposure_min_brightness", True)
    s.set_editor_property("auto_exposure_min_brightness", float(exp_spec["minBrightness"]))
    s.set_editor_property("override_auto_exposure_max_brightness", True)
    s.set_editor_property("auto_exposure_max_brightness", float(exp_spec["maxBrightness"]))
    s.set_editor_property("override_auto_exposure_bias", True)
    s.set_editor_property("auto_exposure_bias", float(exp_spec["bias"]))
    a_ppv.set_editor_property("settings", s)
    actors_summary.append({"label": a_ppv.get_actor_label(), "class": "PostProcessVolume", "role": "fixed-exposure"})

    # Profile cool moon fill point
    for pt in light_prof["points"]:
        at = pt["at"]
        loc = (at[0] * HALF_X, at[1] * HALF_Y, at[2])
        a_pt = spawn_point_light(
            f"SohoLight_{pt['name']}", loc, linear_rgb(pt["colorLinear"]),
            pt["intensity"], pt["radiusUU"],
        )
        actors_summary.append({"label": a_pt.get_actor_label(), "class": "PointLight", "role": "cool-profile-point"})

    # 5 Soho gas/quay lights
    for l in layout["lights"]:
        lbl = f"SohoLight_{l['id']}"
        if lbl in keep_existing_labels and find_actor_by_label(lbl) is not None:
            actors_summary.append({"label": lbl, "class": "PointLight", "role": "local-light-mcp-direct"})
            continue
        lin = hex_to_linear_color(l["colorSrgb"])
        a_l = spawn_point_light(lbl, tuple(l["loc"]), lin, l["intensityCd"], l["radius"])
        actors_summary.append({"label": a_l.get_actor_label(), "class": "PointLight", "role": "local-gas-light"})

    # 6. Niagara FX from EnvLayouts/soho.layout.json
    for fx in layout["fx"]:
        lx, ly, lz = fx["loc"]
        yaw = float(fx.get("yawDeg", 0.0))
        if fx.get("anchor") and fx["anchor"] in prop_lookup:
            ap = prop_lookup[fx["anchor"]]
            ay = math.radians(float(ap.get("yawDeg", 0.0)))
            rx = lx * math.cos(ay) - ly * math.sin(ay)
            ry = lx * math.sin(ay) + ly * math.cos(ay)
            lx, ly, lz = ap["loc"][0] + rx, ap["loc"][1] + ry, ap["loc"][2] + lz
            yaw += float(ap.get("yawDeg", 0.0))
        a_fx = spawn_niagara(f"SohoFX_{fx['id']}", fx["system"], (lx, ly, lz), yaw, float(fx.get("scale", 1.0)))
        actors_summary.append({"label": a_fx.get_actor_label(), "class": "NiagaraActor", "role": "live-fx"})

    # 7. Reference game CameraActors (K1, K2 x1.6 SO01, K2 x2.5 SO01)
    pitch_rad = math.radians(55.0)
    so01 = (-375.67, 0.0, 0.0)
    cams = [
        ("Cam_Soho_K1_Overview", (0.0, 0.0, 0.0), 2340.195),
        ("Cam_Soho_K2_x1p6_SO01", so01, 2340.195 / 1.6),
        ("Cam_Soho_K2_x2p5_SO01", so01, 2340.195 / 2.5),
    ]
    for clbl, focus, dist in cams:
        if find_actor_by_label(clbl):
            sub.destroy_actor(find_actor_by_label(clbl))
        cloc = (focus[0], focus[1] + dist * math.cos(pitch_rad), focus[2] + dist * math.sin(pitch_rad))
        a_cam = sub.spawn_actor_from_class(u.CameraActor, u.Vector(*cloc), u.Rotator(roll=0.0, pitch=-55.0, yaw=-90.0))
        a_cam.set_actor_label(clbl)
        a_cam.set_folder_path("Soho/Cameras")
        cc = a_cam.camera_component
        cc.set_field_of_view(35.0)
        cc.set_aspect_ratio(16.0 / 9.0)
        actors_summary.append({"label": a_cam.get_actor_label(), "class": "CameraActor", "role": "reference-camera"})

    # Save level cleanly
    lvl_sub = u.get_editor_subsystem(u.LevelEditorSubsystem)
    saved = lvl_sub.save_current_level()
    return {
        "level": target_level,
        "saved": bool(saved),
        "actorCount": len(actors_summary),
        "actors": actors_summary,
    }


if __name__ == "__main__":
    print(json.dumps(build_level(), indent=2))
