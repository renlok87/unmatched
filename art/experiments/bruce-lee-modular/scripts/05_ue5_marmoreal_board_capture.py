"""Frame the finished miniatures on the actual S08 board. This process never saves a package."""

import json
import math
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[4] / ".agents/skills/character-model-polish/scripts"))
from live import ARENA, V, R, WORK, Player, actor, asset, digest, project, protect, require, state, static
from ensemble import ROOT, SHOTS, SPEC, MATS
from core_capture import Capture

BOARD = "/Game/EnvMaps/Marmoreal/MI_Marmoreal_MapBoard"
PLATE = list(SHOTS)[5]


def illuminate():
    # All additions and visibility changes live only as long as this offscreen process.
    for a in u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors():
        if isinstance(a, (u.Light, u.SkyLight, u.PostProcessVolume)):
            a.set_actor_hidden_in_game(True)
            a.set_is_temporarily_hidden_in_editor(True)
    for label, pitch, yaw, strength, gloss in [
        ("Key", -48, -117, 2.55, 1.0),
        ("Overhead", -70, 54, 0.59, 0.78),
        ("Fill", -5, -88, 2.3, 0.25),
        ("Bounce", 16, -90, 1.7, 0.18),
        ("Marble", 24, -94, 0.66, 0.14),
        ("Rim", -29, 82, 1.52, 0.61),
    ]:
        a = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(
            u.DirectionalLight, V(0, 0, 500), R(pitch=pitch, yaw=yaw, roll=0)
        )
        a.set_actor_label("Board_BruceLee_" + label)
        c = a.light_component
        c.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
        c.set_editor_property("intensity", strength)
        c.set_editor_property(
            "light_color", u.Color(232, 242, 255, 255) if label == "Rim" else u.Color(255, 246, 234, 255)
        )
        c.set_editor_property("cast_shadows", label == "Key")
        c.set_editor_property("specular_scale", gloss)
    sky = actor(u.SkyLight, (0, 0, 330)).light_component
    sky.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    sky.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    sky.set_editor_property("cubemap", asset("/Engine/EditorMaterials/AssetViewer/EpicQuadPanorama_CC+EV1"))
    sky.set_editor_property("intensity", 1.26)
    sky.set_editor_property("real_time_capture", False)
    sky.set_lower_hemisphere_color(u.LinearColor(0.68, 0.62, 0.56, 1.0))


def board(floor):
    a = static("Board_Marmoreal_RO", asset("/Engine/BasicShapes/Plane"), (0, 0, 0), 180)
    a.set_actor_scale3d(V(8.91333, 5.77333, 1))
    a.static_mesh_component.set_material(0, asset(BOARD))
    tray = static("Board_Tray_RO", asset("/Engine/BasicShapes/Cube"), (0, 0, -50.4))
    tray.set_actor_scale3d(V(9.6, 6.4, 1))
    tray.static_mesh_component.set_material(0, floor)


def main():
    project()
    report = state()
    original = protect()
    source = WORK / "ue5_import_audit.json"
    creation = json.loads(source.read_text(encoding="utf8"))
    require(
        creation["status"] == "OK" and creation["blend_sha256"] == digest(WORK / "blend_qa_audit.json"),
        "Reimport required",
    )
    block = json.loads((WORK / "modular.json").read_text(encoding="utf8"))
    levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
    require(levels.load_level(ARENA), "Cannot open the actual S08Arena")
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    require(str(world.get_path_name()).split(".")[0] == ARENA, "Wrong board world")
    player = Player(block, creation["forward"])
    stone = player.skins["classic"]["materials"]["Pedestal"]
    illuminate()
    board(stone[0])
    budget = SPEC["budgetUU"]
    scale = budget / report["bounds_top_uu"]
    z_base = 0.015
    deck = report["pedestal_z_cm"][1] * scale
    actors = []
    contact_material = asset(MATS + "/M_BruceLee_TableContact", u.Material)
    plane = asset("/Engine/BasicShapes/Plane")

    def shade(key, x, y):
        a = static("Shadow_" + key, plane, (x - 1.6, y + 1.6, 0.04), 0, scale * 1.46)
        a.static_mesh_component.set_cast_shadow(False)
        a.static_mesh_component.set_material(0, contact_material)
        actors.append(a)

    adjacent = {}
    # Neighboring pieces are read-only comparators. They are never a dependency of the hero.
    for key, x, y, rotation in [("KingArthur", -116, 58, 15), ("Medusa", 116, 58, -18)]:
        path = f"/Game/PipelineCandidates/{key}/HPLD/SM_{key}_HP_Showcase"
        mesh = asset(path, u.StaticMesh)
        bounds = mesh.get_bounding_box()
        height = bounds.max.z - bounds.min.z
        require(height > 1, key + " empty geometry")
        ratio = (budget - deck) / height
        plinth = static("Board_" + key + "_Deck", player.pedestal, (x, y, z_base), rotation, scale)
        for i, m in enumerate(stone):
            plinth.static_mesh_component.set_material(i, m)
        unit = static(
            "Board_" + key + "_RO", mesh, (x, y, z_base + deck - ratio * bounds.min.z), rotation, ratio
        )
        unit.static_mesh_component.set_forced_lod_model(1)
        actors.extend([unit, plinth])
        shade(key, x, y)
        adjacent[key] = {"model": path, "height_with_pedestal_uu": round(deck + height * ratio, 5)}
    placements = []
    for skin, x, y, yaw, contact in [
        ("classic", -58, 14, 36, False),
        ("classic", 0, -44, 129, True),
        ("enter_the_dragon", 0, 85, 80, False),
        ("fist_of_fury", 58, 14, 150, False),
    ]:
        clip, frame = ("LungeAttack", 7) if contact else ("Idle", 15)
        _, group = player.spawn(
            "Board_" + skin + "_" + clip,
            (x, y, z_base),
            yaw,
            skin,
            clip,
            frame,
            scale,
            fx="strike" if contact else None,
        )
        actors.extend(group)
        shade(skin + clip, x, y)
        placements.append(dict(skin=skin, clip=clip, frame=frame, xy=[x, y], yaw=yaw))
    pitch = 55.0
    run = 296.0
    aim = (0, 26, 32)
    eye = (aim[0], aim[1] + run, aim[2] + run * math.tan(math.radians(pitch)))
    measured = abs(u.MathLibrary.find_look_at_rotation(V(*eye), V(*aim)).pitch)
    require(abs(measured - pitch) < 0.001, "Board pitch")
    # A just-loaded multi-million-triangle neighbor can be in its DDC build when bounds are ready.
    u.SystemLibrary.execute_console_command(world, "Editor.AsyncAssetCompilationFinishAll")
    shot = {"name": PLATE, "loc": eye, "tgt": aim, "fov": 40.2, "res": SHOTS[PLATE]}
    audit = {
        "hero": "BruceLee",
        "board": "Marmoreal",
        "arena": ARENA,
        "board_material": BOARD,
        "engine": u.SystemLibrary.get_engine_version(),
        "protected_before": original,
        "saved_s08_arena": False,
        "camera": shot,
        "pitch_deg": measured,
        "budgetUU": budget,
        "scale": scale,
        "bounds_top_uu": report["bounds_top_uu"],
        "neighbors": adjacent,
        "players": placements,
        "import_sha256": digest(source),
    }
    Capture(
        world, [shot], ROOT / "scratch/board", WORK / "marmoreal_board_audit.json", audit, {"table": actors}
    )


if __name__ == "__main__":
    main()
