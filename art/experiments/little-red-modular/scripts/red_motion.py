"""Create an optional read-only UE motion proof of all three outfits at 24 fps.

Run inside UnrealEditor.exe via -RenderOffscreen -ExecutePythonScript.
Generated video and chapters stay in export/. The six review images are untouched.
"""

import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import traceback

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import red_ue as red
from red_design import ROOT, CLIPS, SKINS, UE
from red_reel import STEPS, timeline, effects

DEST = ROOT / "export"
FRAMES = ROOT / "scratch" / "motion"
OUT = DEST / "little_red_motion.mp4"
REPORT = DEST / "little_red_motion.json"
LEVEL = UE + "/L_LittleRedModularShowcase"
SAMPLE_RATE = 24
# Calibrated against the projected hulls of all 208 animation samples.
# Leave more space on the right for the hoodless figure in profile.
STAGING = ((165, -9), (10, -36), (-185, 35))
FOV = 30.85
TRACK = DEST / "audio/motion.wav"


def run_checked(*cmd):
    proc = subprocess.run(cmd, capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW, timeout=300)
    if proc.returncode:
        raise RuntimeError(proc.stderr.decode(errors="replace")[-1200:])
    return proc.stdout


def encode(frames, chapters):
    meta = [
        ";FFMETADATA1",
        "title=Little Red Riding Hood  ·  Three skins  /  Seven clips",
        "artist=Unmatched",
    ]
    for name, start, stop in chapters:
        meta.extend(["[CHAPTER]", "TIMEBASE=1/24", f"START={start}", f"END={stop}", f"title={name}"])
    chapter_file = FRAMES / "chapters.ffmeta"
    chapter_file.write_text("\n".join(meta) + "\n", encoding="utf-8")
    tmp = FRAMES / "little_red_motion.mp4"
    run_checked(
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-framerate",
        "24",
        "-i",
        str(FRAMES / "%04d.png"),
        "-f",
        "ffmetadata",
        "-i",
        str(chapter_file),
        "-i",
        str(TRACK),
        "-map",
        "0:v:0",
        "-map",
        "2:a:0",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-map_metadata",
        "1",
        "-map_chapters",
        "1",
        "-t",
        str(frames / SAMPLE_RATE),
        "-vf",
        "scale=1920:1080:flags=lanczos:out_color_matrix=bt709,format=yuv420p",
        "-c:v",
        "libx264",
        "-crf",
        "14",
        "-preset",
        "fast",
        "-threads",
        "6",
        "-colorspace",
        "bt709",
        "-color_primaries",
        "bt709",
        "-color_trc",
        "bt709",
        "-movflags",
        "+faststart",
        str(tmp),
    )
    probe = json.loads(
        run_checked(
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_streams",
            "-show_chapters",
            "-of",
            "json",
            str(tmp),
        )
    )
    video = probe["streams"][0]
    if (video["width"], video["height"], video["avg_frame_rate"], int(video["nb_frames"])) != (
        1920,
        1080,
        "24/1",
        frames,
    ):
        raise ValueError("Unexpected encoding")
    if [a["tags"]["title"] for a in probe["chapters"]] != list(STEPS):
        raise ValueError("Missing MP4 chapters")
    tmp.replace(OUT)
    return hashlib.sha256(OUT.read_bytes()).hexdigest()


def main():
    for name in ("ffmpeg", "ffprobe"):
        if not shutil.which(name):
            raise RuntimeError("Missing " + name)
    qa = json.loads((ROOT / "work/ue5_qa_audit.json").read_bytes())
    if qa["status"] != "PASS" or qa["p0_count"] or qa["ue_root"] != UE:
        raise ValueError("Import and verify the model before rendering motion")
    pkg = ROOT.parents[2] / "unreal/Unmatched/Content" / (LEVEL.removeprefix("/Game/") + ".umap")
    original = hashlib.sha256(pkg.read_bytes()).hexdigest()
    if not u.get_editor_subsystem(u.LevelEditorSubsystem).load_level(LEVEL):
        raise ValueError(LEVEL)
    world = u.EditorLevelLibrary.get_editor_world()
    if world.get_path_name().split(".")[0] != LEVEL:
        raise ValueError(world.get_path_name())
    for ob in u.EditorLevelLibrary.get_all_level_actors():
        if ob.get_actor_label().startswith("Turn_"):
            ob.set_actor_hidden_in_game(True)
            ob.set_is_temporarily_hidden_in_editor(True)
    assets = red.load_assets()
    leaders = []
    groups = []
    arcs = []
    for idx, (lateral, yaw) in enumerate(STAGING):
        leader, group = red.spawn(assets, f"Motion_{idx}", u.Vector(0, lateral, 0), yaw, idx)
        leaders.append(leader)
        groups.append(group)
        arc = u.EditorLevelLibrary.spawn_actor_from_class(
            u.StaticMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, 0)
        )
        sm = arc.static_mesh_component
        sm.set_mobility(u.ComponentMobility.MOVABLE)
        sm.set_static_mesh(assets[1]["SM_LittleRed_Slash"])
        sm.set_cast_shadow(False)
        sm.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        sm.set_visibility(False)
        arcs.append(arc)
    frames, chapters = timeline()
    sound = json.loads(TRACK.with_suffix(".json").read_bytes())
    if (
        sound["frame_count"] != len(frames)
        or sound["sha256"] != hashlib.sha256(TRACK.read_bytes()).hexdigest()
    ):
        raise ValueError("Mismatched audio timeline")
    data = dict(
        ue_level=LEVEL,
        engine=u.SystemLibrary.get_engine_version(),
        fps=SAMPLE_RATE,
        frames=len(frames),
        shots=chapters,
        audio_sha256=sound["sha256"],
        lateral_cm_and_yaw_deg=STAGING,
        horizontal_fov_deg=FOV,
        skins=[s["id"] for s in SKINS],
        master_sha256=qa["source_check"]["master_sha256"],
    )
    FRAMES.mkdir(exist_ok=True, parents=True)
    DEST.mkdir(exist_ok=True, parents=True)

    class Reel(red.ReportCapture):
        def __init__(self, *args):
            super().__init__(*args)
            pp = self.cap.get_editor_property("post_process_settings")
            pp.set_editor_property("auto_exposure_bias", -0.43)
            pp.set_editor_property("override_ambient_occlusion_intensity", True)
            pp.set_editor_property("ambient_occlusion_intensity", 1.08)
            self.cap.set_editor_property("post_process_settings", pp)
            self.movement = {k: set() for k in STEPS}

        def tick(self, delta):
            try:
                self.frame += 1
                if self.frame == 1:
                    self.cap.set_editor_property("fov_angle", FOV)
                    pos, target = u.Vector(970, 0, 152), u.Vector(0, 0, 104)
                    self.cam_actor.set_actor_location_and_rotation(
                        pos, u.MathLibrary.find_look_at_rotation(pos, target), False, False
                    )
                    u.RenderingLibrary.resize_render_target2d(self.rt, 2880, 1620)
                    self.audit["ssaa"] = 1.5
                if self.frame <= 60:
                    if self.frame in (32, 55):
                        self.cap.capture_scene()
                    return
                if self.shot_idx == len(frames):
                    self.audit["level_unchanged"] = hashlib.sha256(pkg.read_bytes()).hexdigest() == original
                    if not self.audit["level_unchanged"]:
                        raise ValueError("Changed showcase")
                    self.audit["sampled_transforms"] = {k: len(v) for k, v in self.movement.items()}
                    if any(len(v) < 4 for v in self.movement.values()):
                        raise RuntimeError("Animation did not advance")
                    self.audit["mp4_sha256"] = encode(self.shot_idx, chapters)
                    self.finish()
                    return
                key, shot_frame = frames[self.shot_idx]
                frame = min(shot_frame, CLIPS[key]["frames"])
                pulse, ash, strength = effects(key, shot_frame)
                if self.state == "warmup":
                    for c, group in zip(leaders, groups):
                        red.set_cpd_on_group(
                            group, hit_tint=pulse, dissolve=ash, dissolve_style=float(ash > 0)
                        )
                        # In SingleNode mode OverrideAnimationData alone keeps the current
                        # AnimInstance alive. Seek the instance before forcing a bone refresh.
                        if frame == 0:
                            c.set_animation(assets[2][key])
                        c.set_position(frame / SAMPLE_RATE, False)
                        c.override_animation_data(
                            assets[2][key],
                            is_looping=False,
                            is_playing=False,
                            position=frame / SAMPLE_RATE,
                            play_rate=0.0,
                        )
                        if hasattr(c, "tick_animation"):
                            c.tick_animation(0.0, False)
                        if hasattr(c, "refresh_bone_transforms"):
                            c.refresh_bone_transforms()
                    self.state = "pose"
                elif self.state == "pose":
                    for c, arc, (_, yaw) in zip(leaders, arcs, STAGING):
                        arc.static_mesh_component.set_visibility(strength > 0)
                        if strength:
                            xf = c.get_socket_transform(
                                u.Name("Socket_HandR_Axe"), u.RelativeTransformSpace.RTS_WORLD
                            )
                            at = xf.translation + u.MathLibrary.transform_direction(xf, u.Vector(0, 0, 21))
                            arc.set_actor_location_and_rotation(
                                at + u.Vector(-9, 4, 1),
                                u.Rotator(pitch=0, yaw=yaw - 18, roll=-43 + (7 - frame) * 7),
                                False,
                                False,
                            )
                            arc.set_actor_scale3d(u.Vector(strength, strength, strength))
                    self.cap.capture_scene()
                    self.state = "expose"
                elif self.state == "expose":
                    self.cap.capture_scene()
                    self.state = "write"
                elif self.state == "write":
                    loc = leaders[0].get_socket_location(u.Name("hand_r"))
                    self.movement[key].add(tuple(round(x, 4) for x in (loc.x, loc.y, loc.z)))
                    if frame == 5 and len(self.movement[key]) < 2:
                        raise RuntimeError(f"Frozen pose during {key}")
                    if abs(leaders[0].get_position() - frame / SAMPLE_RATE) > 0.0002:
                        raise ValueError(f"Playback time mismatch on {key} {frame}")
                    filename = f"{self.shot_idx:04d}.png"
                    path = FRAMES / filename
                    # A failed export must never silently reuse a previous take.
                    path.unlink(missing_ok=True)
                    u.RenderingLibrary.export_render_target(world, self.rt, str(FRAMES), filename)
                    if path.stat().st_size < 240000:
                        raise ValueError(filename)
                    if self.shot_idx % 24 == 0:
                        u.log(f"LittleRed motion {self.shot_idx}/{len(frames)} {key} {frame}")
                    self.shot_idx += 1
                    self.state = "warmup"
            except Exception:
                u.log_error(traceback.format_exc())
                self.finish(ok=False)

    Reel(world, [], FRAMES, REPORT, data, {})


if __name__ == "__main__":
    try:
        main()
    except Exception:
        u.log_error(traceback.format_exc())
        u.SystemLibrary.execute_console_command(u.EditorLevelLibrary.get_editor_world(), "QUIT_EDITOR")
        sys.exit(1)
