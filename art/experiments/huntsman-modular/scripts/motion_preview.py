"""Additional 24 fps motion check from the existing UE showcase. Never save the loaded level."""

from pathlib import Path
import hashlib
import importlib
import json
import math
import os
import sys
import traceback
import unreal as u

S = Path(__file__).resolve().parent
sys.path[:0] = [str(S), str(S.parents[3] / ".agents/skills/character-model-polish/scripts")]
import modular_common_ue5 as mcu
from lookdev import BASE, DATA
from ue_content import LEVEL, SOCKET, load_assets
from ue_studio import character, set_cpd_on_group

BOARD = os.environ.get("H17_BOARD_REEL") == "1"
CAPTURES = BASE / ("scratch/board" if BOARD else "scratch")
DEST = CAPTURES / "reel"
REPORT = CAPTURES / "motion_frames.json"
TEST = os.environ.get("HUNTSMAN_REEL_CHECK") == "1"
SIZE = (1536, 864) if TEST else (3072, 1728)
CAST = [("camp_hatless", 166.0, -34.0), ("classic", 0.0, 4.0), ("winter_wolf", -166.0, 43.0)]
ORDER = ("Idle", "WalkCycle", "LungeAttack", "HitReact", "DefenseBlock", "DeathSettle", "Victory")


class Reel(mcu.UE5ShowcaseCaptureV2):
    """Advance the actual LeaderPose bodies and their attached props, one exact key per capture."""

    def __init__(self, world, assets):
        self.cast = []
        self.animations = assets[2]
        self.index = 0
        self.schedule = []
        self.files = set()
        self.wrists = []
        self.peak = 0.0
        for skin, y, angle in CAST:
            leader, group = character(assets, "Film_" + skin, u.Vector(0.0, y, 0.0), angle, skin, frame=0)
            (prop,) = [a for a in group if a.get_actor_label().endswith("_Axe")]
            self.cast.append((leader, group, prop))
        for name in ORDER:
            frames = DATA["animation_library"]["clips"][name]["frames"]
            self.schedule.extend((name, i) for i in range(frames + 1))
        if TEST:
            self.schedule = [
                ("Idle", 0),
                ("Idle", 15),
                ("WalkCycle", 6),
                ("WalkCycle", 18),
                ("DefenseBlock", 11),
                ("LungeAttack", 7),
                ("HitReact", 5),
                ("DeathSettle", 28),
                ("Victory", 18),
            ]
        super().__init__(
            world,
            [],
            DEST,
            REPORT,
            dict(fps=24, clips=list(ORDER), skins=[s for s, _, _ in CAST], resolution=SIZE),
            {},
        )
        self.rt = u.RenderingLibrary.create_render_target2d(world, *SIZE, u.TextureRenderTargetFormat.RTF_RGBA8)
        self.cap.set_editor_property("texture_target", self.rt)
        start = u.Vector(1430.0, 0.0, 195.0)
        target = u.Vector(0.0, 0.0, 121.0)
        self.cam_actor.set_actor_location_and_rotation(
            start, u.MathLibrary.find_look_at_rotation(start, target), False, False
        )
        self.cap.set_editor_property("fov_angle", math.degrees(2.0 * math.atan2(270.0, 1430.0)))
        pps = self.cap.get_editor_property("post_process_settings")
        for prop, val in [
            ("ambient_occlusion_intensity", 0.44),
            ("ambient_occlusion_power", 1.33),
            ("ambient_occlusion_bias", 0.42),
            ("ambient_occlusion_quality", 93.0),
            ("ambient_occlusion_radius", 6.0),
            ("ambient_occlusion_radius_in_ws", True),
            ("motion_blur_amount", 0.0),
        ]:
            pps.set_editor_property("override_" + prop, True)
            pps.set_editor_property(prop, val)
        self.cap.set_editor_property("post_process_settings", pps)

    def pose(self, clip, k):
        for c, group, prop in self.cast:
            c.set_animation(self.animations[clip])
            c.set_position(k / 24.0, False)
            c.stop()
            c.override_animation_data(
                self.animations[clip], is_looping=False, is_playing=False, position=k / 24.0, play_rate=0.0
            )
            if hasattr(c, "tick_animation"):
                c.tick_animation(0.0, False)
            if hasattr(c, "refresh_bone_transforms"):
                c.refresh_bone_transforms()
            tint = 0.78 * math.exp(-(((k - 5.0) / 2.7) ** 2)) if clip == "HitReact" else 0.0
            set_cpd_on_group(group, tint, 0.0, 0.0)

    def tick(self, dt):
        try:
            self.frame += 1
            if self.frame < 86:
                return
            if self.index == len(self.schedule):
                if len(self.files) != len(self.schedule):
                    raise RuntimeError("Repeated motion frames")
                self.audit.update(
                    count=self.index,
                    max_attachment_error_cm=self.peak,
                    master_sha256=json.loads((BASE / "work/master_readback.json").read_text())["sha256"],
                )
                self.finish(ok=True)
                return
            clip, k = self.schedule[self.index]
            if self.state in ("warmup", "set"):
                self.pose(clip, k)
                self.wait_until = self.frame + (7 if not k else 2)
                self.state = "ready"
            elif self.state == "ready" and self.frame >= self.wait_until:
                for c, _, prop in self.cast:
                    distance = (c.get_socket_location(u.Name(SOCKET)) - prop.get_actor_location()).length()
                    self.peak = max(distance, self.peak)
                    if distance > 0.001:
                        raise ValueError((clip, k, distance))
                center = self.cast[1][0]
                if abs(center.get_position() - k / 24.0) > 0.0001:
                    raise RuntimeError(f"Expected {clip} {k / 24.0}, got {center.get_position()}")
                wrist = center.get_socket_location(u.Name(SOCKET))
                if TEST:
                    u.log(f"[HUNTSMAN_REEL] {clip} {k} {wrist}")
                self.wrists.append((wrist.x, wrist.y, wrist.z))
                if self.index == 6 and len(set(self.wrists)) < 4:
                    raise RuntimeError("Frozen animation")
                self.cap.capture_scene()
                self.state = "write"
            elif self.state == "write":
                name = f"{clip}_{k:03d}.png"
                u.RenderingLibrary.export_render_target(self.world, self.rt, str(DEST), name)
                path = DEST / name
                if not path.is_file() or path.stat().st_size < 10000:
                    raise ValueError(path)
                self.files.add(name)
                self.index += 1
                self.state = "set"
                if k == 0 or self.index % 24 == 0:
                    u.log(f"[HUNTSMAN_REEL] {clip} {k}, {self.index}/{len(self.schedule)}")
        except Exception:
            u.log_error(traceback.format_exc())
            self.finish(ok=False)


def main():
    umap = BASE.parents[2] / "unreal/Unmatched/Content" / (LEVEL.removeprefix("/Game/") + ".umap")
    level_hash = hashlib.sha256(umap.read_bytes()).hexdigest()
    editor = u.get_editor_subsystem(u.LevelEditorSubsystem)
    if not editor.load_level(LEVEL):
        raise RuntimeError(LEVEL)
    world = u.EditorLevelLibrary.get_editor_world()
    if world.get_path_name().split(".")[0] != LEVEL:
        raise RuntimeError(world.get_name())
    for a in u.EditorLevelLibrary.get_all_level_actors():
        if a.get_actor_label().startswith("Huntsman_"):
            a.set_actor_hidden_in_game(True)
            a.set_is_temporarily_hidden_in_editor(True)
    DEST.mkdir(parents=True, exist_ok=True)
    assets = load_assets(board=BOARD)
    film = Reel(world, assets)
    if BOARD:
        if not all("/Board/" in p for p in assets[-1]["meshes"].values()):
            raise RuntimeError("Wrong game assets for board reel")
        sync = importlib.import_module("06_sync_s08_heroes_v2")
        sync.verify_board()
        film.audit["board_meshes"] = assets[-1]["meshes"]
        film.audit["board_packages"] = sync.board_checksums()
    film.audit["showcase_sha256"] = level_hash


if __name__ == "__main__":
    main()
