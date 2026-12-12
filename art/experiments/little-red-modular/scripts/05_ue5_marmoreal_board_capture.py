"""Read-only Marmoreal capture, verifying package identity and the real optical axis."""

import json
import math
import hashlib
import sys
import traceback
from pathlib import Path

import unreal as u

SCRIPT_DIR = Path(__file__).resolve().parent
EXP_ROOT = SCRIPT_DIR.parent
REPO_ROOT = EXP_ROOT.parents[2]
COMMON_DIR = REPO_ROOT / ".agents" / "skills" / "character-model-polish" / "scripts"
sys.path.insert(0, str(COMMON_DIR))

sys.path.insert(0, str(SCRIPT_DIR))
import modular_common_ue5 as mcu  # noqa: E402
import red_ue as red  # noqa: E402
from red_design import MESH, SPEC, UE as UE_ROOT  # noqa: E402

RENDER_DIR = EXP_ROOT / "renders"
META_PATH = EXP_ROOT / "work" / "marmoreal_board_audit.json"

TAG = "LITTLERED_MARMOREAL_RO"


def _load(path: str):
    a = u.load_asset(path)
    if a is None:
        raise RuntimeError(f"Failed loading UE5 asset: {path}")
    return a


def main():
    intended = "/Game/S08/Maps/S08Arena"
    # Resolve the same startup arena in checkouts that keep it directly below S08.
    config = (REPO_ROOT / "unreal/Unmatched/Config/DefaultEngine.ini").read_text(encoding="utf-8-sig")
    mapped = next(
        line.split("=", 1)[1].strip() for line in config.splitlines() if line.startswith("GameDefaultMap=")
    )
    if mapped not in (intended, "/Game/S08/S08Arena"):
        raise ValueError("Unexpected project arena " + mapped)
    root = REPO_ROOT / "unreal/Unmatched/Content"
    package = intended if (root / "S08/Maps/S08Arena.umap").is_file() else mapped
    arena = root / (package.removeprefix("/Game/") + ".umap")
    sha = hashlib.sha256(arena.read_bytes()).hexdigest()
    level_sub = u.get_editor_subsystem(u.LevelEditorSubsystem)
    if not level_sub.load_level(package):
        raise RuntimeError(package)
    world = u.EditorLevelLibrary.get_editor_world()
    if world.get_path_name().split(".")[0] != package:
        raise RuntimeError(world.get_path_name())
    assets = red.load_assets()
    ped_sm = assets[1][MESH["Pedestal"]]
    mi_ped_rim_s1, mi_ped_top_s1 = assets[3][0]["materials"]["Pedestal"]
    topology = json.loads(
        (REPO_ROOT / "backend/prisma/fixtures/boards/marmoreal.topology.json").read_text(
            encoding="utf-8-sig"
        )
    )
    if topology["map"] != "marmoreal" or topology["source"]["size"] != [1337, 866]:
        raise ValueError("Map dimensions changed")
    centers = {s["id"]: s["layout"] for s in topology["spaces"]}
    occupied = {}

    def cell(space):
        uv = centers[space]
        x, y = (
            (axis * 0.5 - uv[key]) * topology["uuPerPx"]
            for axis, key in zip(topology["source"]["size"], ("x", "y"))
        )
        occupied[space] = [round(x, 4), round(y, 4)]
        return x, y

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
    key = u.EditorLevelLibrary.spawn_actor_from_class(
        u.DirectionalLight, u.Vector(0, 0, 500), u.Rotator(pitch=-24.0, yaw=-104.0, roll=0.0)
    )
    key.light_component.set_editor_property("intensity", 3.46)
    key.light_component.set_editor_property("light_color", u.Color(r=255, g=246, b=234, a=255))
    key.light_component.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    key.light_component.set_editor_property("cast_shadows", True)

    fill_face = u.EditorLevelLibrary.spawn_actor_from_class(
        u.DirectionalLight, u.Vector(0, 0, 500), u.Rotator(pitch=-4.0, yaw=-88.0, roll=0.0)
    )
    fill_face.set_actor_label("Temp_CameraFaceFill")
    fill_face.light_component.set_editor_property("intensity", 3.64)
    fill_face.light_component.set_editor_property("light_color", u.Color(r=255, g=246, b=234, a=255))
    fill_face.light_component.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    fill_face.light_component.set_editor_property("cast_shadows", False)
    fill_face.light_component.set_editor_property("specular_scale", 0.24)

    hero_low_fill = u.EditorLevelLibrary.spawn_actor_from_class(
        u.DirectionalLight, u.Vector(0, 0, 500), u.Rotator(pitch=+16.0, yaw=-90.0, roll=0.0)
    )
    hero_low_fill.set_actor_label("Temp_HeroLowFaceFill")
    hero_low_fill.light_component.set_editor_property("intensity", 6.28)
    hero_low_fill.light_component.set_editor_property("light_color", u.Color(r=255, g=246, b=234, a=255))
    hero_low_fill.light_component.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    hero_low_fill.light_component.set_editor_property("cast_shadows", False)
    hero_low_fill.light_component.set_editor_property("specular_scale", 0.18)

    bounce_marble = u.EditorLevelLibrary.spawn_actor_from_class(
        u.DirectionalLight, u.Vector(0, 0, 500), u.Rotator(pitch=+24.0, yaw=-90.0, roll=0.0)
    )
    bounce_marble.set_actor_label("Temp_MarbleGroundBounce")
    bounce_marble.light_component.set_editor_property("intensity", 1.35)
    bounce_marble.light_component.set_editor_property("light_color", u.Color(r=255, g=242, b=226, a=255))
    bounce_marble.light_component.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    bounce_marble.light_component.set_editor_property("cast_shadows", False)
    bounce_marble.light_component.set_editor_property("specular_scale", 0.14)

    sky = u.EditorLevelLibrary.spawn_actor_from_class(
        u.SkyLight, u.Vector(0, 0, 400), u.Rotator(pitch=0.0, yaw=0.0, roll=0.0)
    )
    cube_ib = u.load_asset("/Engine/EditorMaterials/AssetViewer/EpicQuadPanorama_CC+EV1")
    if cube_ib is not None:
        sky.light_component.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
        sky.light_component.set_editor_property("cubemap", cube_ib)
        sky.light_component.set_editor_property("intensity", 1.77)
    else:
        raise RuntimeError("Missing studio cubemap")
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

    top = u.EditorLevelLibrary.spawn_actor_from_class(
        u.DirectionalLight, u.Vector(0, 0, 490), u.Rotator(pitch=-74.0, yaw=-78.0, roll=0.0)
    )
    top.set_actor_label("Temp_OpenSkyFill")
    top.light_component.set_editor_property("intensity", 2.72)
    top.light_component.set_editor_property("light_color", u.Color(r=223, g=236, b=255, a=255))
    top.light_component.set_editor_property("cast_shadows", False)
    top.light_component.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    top.light_component.set_editor_property("specular_scale", 0.24)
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

    fit = json.loads((EXP_ROOT / "work/blend_qa_audit.json").read_text())
    if fit["status"] != "PASS":
        raise RuntimeError("No verified figure height")
    board_scale = SPEC["budgetUU"] / fit["bounds_top_uu"]
    z_base = 0.0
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

    def unit(label, xy, yaw, skin=0, clip="Idle", frame=15):
        _, grp = red.spawn(assets, label, u.Vector(*xy, z_base), yaw, skin, clip, frame)
        grp[0].set_actor_scale3d(u.Vector(board_scale, board_scale, board_scale))
        grp[-1].set_actor_scale3d(u.Vector(board_scale, board_scale, board_scale))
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
        cell("M19"),
        15.0,
        budget_uu=87.999,
    )

    g1 = unit("Board_Red", cell("M18"), 78.0)
    g2 = unit("Board_Contact", cell("M22"), 120.0, 0, "LungeAttack", 7)
    g3 = unit("Board_Wolf", cell("M15"), 100.0, 1)
    g5 = unit("Board_Village", cell("M17"), 108.0, 2)
    g_n2 = _spawn_neighbor_hero_ro(
        "Neighbor_Medusa_RO",
        "/Game/PipelineCandidates/Medusa/HPLD/SM_Medusa_HP_Showcase.SM_Medusa_HP_Showcase",
        cell("M14"),
        -18.0,
        budget_uu=87.999,
    )

    pitch = 55.0
    distance = 593.0
    dy = distance * math.cos(math.radians(pitch))
    dz = distance * math.sin(math.radians(pitch))
    target = (-3.0, 16.5, 29.0)
    pos = (target[0], target[1] + dy, target[2] + dz)
    observed = abs(u.MathLibrary.find_look_at_rotation(u.Vector(*pos), u.Vector(*target)).pitch)
    if abs(observed - pitch) > 0.001:
        raise ValueError(observed)
    shots = [
        {
            "name": "06_marmoreal_board_55deg.png",
            "res": (1920, 1080),
            "loc": pos,
            "tgt": target,
            "fov": 43.0,
            "visible_groups": None,
        }
    ]
    audit = {
        "hero": "LittleRed",
        "board": "Marmoreal",
        "requested_package": intended,
        "loaded_package": world.get_path_name(),
        "source_sha256": sha,
        "pitch_deg": round(observed, 4),
        "board_scale": round(board_scale, 8),
        "figure_uu": round(board_scale * fit["bounds_top_uu"], 4),
        "cell_centers_uu": occupied,
        "scale_neighbors_ro": ["KingArthur", "Medusa"],
        "saved_s08_arena": False,
    }

    class Capture(red.Capture):
        def finish(self, ok=True):
            if ok:
                import subprocess

                try:
                    subprocess.run(
                        ["python", str(SCRIPT_DIR / "red_panels.py"), "board", str(self.render_dir)],
                        check=True,
                        creationflags=subprocess.CREATE_NO_WINDOW,
                    )
                except Exception as exc:
                    u.log_error(str(exc))
                    ok = False
            self.audit["sha256_after"] = hashlib.sha256(arena.read_bytes()).hexdigest()
            super().finish(ok=ok and self.audit["sha256_after"] == sha)

    Capture(world, shots, RENDER_DIR, META_PATH, audit, {"all": g_n1 + g1 + g2 + g3 + g5 + g_n2})


if __name__ == "__main__":
    try:
        main()
    except Exception:
        u.log_error(traceback.format_exc())
        w = u.EditorLevelLibrary.get_editor_world()
        if w:
            u.SystemLibrary.execute_console_command(w, "QUIT_EDITOR")
        sys.exit(1)
