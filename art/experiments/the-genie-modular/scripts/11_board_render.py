"""Compare the game meshes under the exact same studio and arena cameras, read only."""

from pathlib import Path
import importlib
import os
import sys
import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import thegenie_contract as pc


def main():
    (pc.BASE / "board/renders").mkdir(exist_ok=True, parents=True)
    if os.environ.get("THEGENIE_ARENA") == "1":
        importlib.import_module("05_ue5_marmoreal_board_capture").main(game=True)
        return
    studio = importlib.import_module("04_ue5_import_and_render")
    sub = u.get_editor_subsystem(u.LevelEditorSubsystem)
    assert sub.load_level(pc.UE_LEVEL)
    world = u.EditorLevelLibrary.get_editor_world()
    assert world.get_path_name().split(".")[0] == pc.UE_LEVEL
    for actor in u.EditorLevelLibrary.get_all_level_actors():
        if actor.get_actor_label().startswith("TheGenie_"):
            actor.destroy_actor()
    studio.capture(world, pc.board_block(), dict(hero="TheGenie", game=True), game=True)


if __name__ == "__main__":
    main()
