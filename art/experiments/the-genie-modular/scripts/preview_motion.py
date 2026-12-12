"""Optional three-angle proof reel made from the final UE sequences.

Run with the system Python after 07. The subprocess opens only the saved
TheGenie studio and never saves a level. No camera cuts within a sequence.
"""

import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import traceback

SCRIPT = Path(__file__).resolve()
sys.path.insert(0, str(SCRIPT.parent))
import thegenie_contract as pc

OUTPUT = pc.BASE / "export/TheGenie-motion.mp4"
FPS = 24
ORDER = ("Idle", "Walk", "LungeAttack", "HitReact", "DefenseBlock", "DeathSettle", "Victory")
ANGLES = (15.0, -70.0, -35.0)
STUDIO = pc.ROOT / "unreal/Unmatched/Content" / (pc.UE_LEVEL[6:] + ".umap")


def in_editor(folder):
    import unreal as u

    sys.path.insert(0, str(pc.ROOT / ".agents/skills/character-model-polish/scripts"))
    import modular_common_ue5 as common

    sub = u.get_editor_subsystem(u.LevelEditorSubsystem)
    assert sub.load_level(pc.UE_LEVEL)
    world = u.EditorLevelLibrary.get_editor_world()
    assert world.get_path_name().split(".")[0] == pc.UE_LEVEL
    for actor in u.EditorLevelLibrary.get_all_level_actors():
        if actor.get_actor_label().startswith("TheGenie_"):
            actor.destroy_actor()

    def load(path):
        assert path.startswith(pc.UE + "/")
        asset = u.load_asset(path)
        if asset is None:
            raise RuntimeError(path)
        return asset

    mod = pc.block()
    sequences = {key: load(mod["clips"][key]) for key in ORDER}
    parts = {p["id"]: load(p["meshPath"]) for p in mod["parts"]}
    props = {p["meshPath"].split("/")[-1]: load(p["meshPath"]) for p in mod["props"]}
    body = load(mod["bodyMeshPath"])
    plinth = load(mod["pedestalMeshPath"])
    jobs = [(key, n) for key in ORDER for n in range(int(u.AnimationLibrary.get_num_frames(sequences[key])))]
    leaders, groups = [], {}
    for i, (angle, y) in enumerate(zip(ANGLES, (180, 7, -186))):
        skin = pc.runtime_skin(mod, i, load)
        leader, actors = common.spawn_modular_character(
            "TheGenieClip" + str(i),
            u.Vector(0, y, 0),
            u.Rotator(pitch=0, yaw=angle, roll=0),
            body,
            parts,
            props,
            skin,
            sequences["Idle"],
            0.0,
            plinth,
            skin["materials"]["Pedestal"][0],
        )
        leaders.append(leader)
        groups[skin["id"]] = actors
    trace = json.loads((pc.WORK / "pose_reference_cm.dat").read_bytes())
    joints = trace["joints"]
    sign = json.loads((pc.WORK / "ue5_qa_audit.json").read_bytes())["motion_readback"]["axis_left_y"]

    class Video(common.UE5ShowcaseCaptureV2):
        def tick(self, _dt):
            try:
                self.frame += 1
                if self.frame < 72:
                    return
                if self.state == "warmup":
                    self.rt = u.RenderingLibrary.create_render_target2d(
                        world, 2560, 1440, u.TextureRenderTargetFormat.RTF_RGBA8
                    )
                    self.cap.set_editor_property("texture_target", self.rt)
                    self.cap.set_editor_property("fov_angle", math.degrees(2 * math.atan(310 / 1550)))
                    p = u.Vector(1550, -5, 175)
                    self.cam_actor.set_actor_location_and_rotation(
                        p, u.MathLibrary.find_look_at_rotation(p, u.Vector(0, -5, 125)), False, False
                    )
                    self.state = "pose"
                if self.shot_idx == len(jobs):
                    self.finish(True)
                    return
                key, n = jobs[self.shot_idx]
                if self.state == "pose":
                    for leader in leaders:
                        if n == 0:
                            leader.set_animation(sequences[key])
                        leader.set_position(float(n / FPS), False)
                        leader.override_animation_data(
                            sequences[key],
                            is_looping=False,
                            is_playing=False,
                            position=float(n / FPS),
                            play_rate=0.0,
                        )
                    self.wait_until = self.frame + (10 if n == 0 else 2)
                    self.state = "view"
                elif self.state == "view" and self.frame >= self.wait_until:
                    # Read back real posed component joints to catch stale frames.
                    values = trace["clips"]["WalkCycle" if key == "Walk" else key][n]
                    for leader in leaders:
                        for joint in ("hand_l", "hand_r", "head", "foot_r", "foot_l"):
                            actual = leader.get_socket_transform(
                                u.Name(joint), u.RelativeTransformSpace.RTS_COMPONENT
                            ).translation
                            x, y, z = values[joints.index(joint)]
                            err = math.dist((actual.x, actual.y, actual.z), (-y, sign * x, z))
                            if err > 0.15:
                                raise RuntimeError(
                                    (key, n, joint, err, leader.get_position(), actual, (x, y, z))
                                )
                            self.audit["max_error_cm"] = max(err, self.audit["max_error_cm"])
                    self.cap.capture_scene()
                    self.wait_until = self.frame + (4 if n == 0 else 1)
                    self.state = "export"
                elif self.state == "export" and self.frame >= self.wait_until:
                    file = f"frame-{self.shot_idx:04d}.png"
                    u.RenderingLibrary.export_render_target(world, self.rt, str(folder), file)
                    assert (folder / file).stat().st_size > 100000
                    self.shot_idx += 1
                    self.audit["frames"] = self.shot_idx
                    if n == 0:
                        u.log(f"[TheGenieMotion] {key} at {self.shot_idx-1}")
                    self.state = "pose"
            except Exception:
                u.log_error(traceback.format_exc())
                self.finish(False)

    Video(
        world,
        jobs,
        folder,
        folder / "motion.json",
        {"max_error_cm": 0.0, "fps": FPS, "angles": ANGLES},
        groups,
    )


def record():
    import hashlib
    import tempfile
    from PIL import Image

    if not __debug__ or not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        raise RuntimeError("Use Python with assertions and ffmpeg / ffprobe on PATH")
    audit = json.loads((pc.WORK / "ue5_qa_audit.json").read_bytes())
    assert audit["status"] == "PASS" and audit["motion_readback"]["samples"] == sum(
        n + 1 for n in audit["frames_at_24fps"].values()
    )
    assert (
        hashlib.sha256((pc.WORK / "pose_reference_cm.dat").read_bytes()).hexdigest()
        == audit["motion_readback"]["sha256"]
    )
    assert pc.studio_packages() == audit["packages"]
    total = sum(audit["frames_at_24fps"].values())
    project = pc.ROOT / "unreal/Unmatched/Unmatched.uproject"
    editor = Path("C:/Program Files/Epic Games/UE_5.9/Engine/Binaries/Win64/UnrealEditor.exe")
    before = hashlib.sha256(STUDIO.read_bytes()).digest()
    with tempfile.TemporaryDirectory(prefix="reel-", dir=pc.BASE / "scratch") as tmp:
        folder = Path(tmp)
        log = pc.WORK / "preview.ue.log"
        with (pc.WORK / "preview.out").open("wb") as out:
            subprocess.run(
                [
                    editor,
                    project,
                    "-RenderOffscreen",
                    "-unattended",
                    "-Multiprocess",
                    "-nop4",
                    "-nosplash",
                    "-nosound",
                    "-NoAutoSave",
                    "-NoLiveCoding",
                    "-NoRestoreOpenAssets",
                    "-stdout",
                    "-FullStdOutLogOutput",
                    f"-abslog={log}",
                    f"-ExecutePythonScript={SCRIPT}",
                    "-DisablePlugins=AIAssistant,ModelContextProtocol",
                    "-ExecCmds=t.MaxFPS 30,r.ScreenPercentage 100",
                ],
                env={**os.environ, "THEGENIE_CLIP_DIR": str(folder)},
                cwd=pc.ROOT,
                stdout=out,
                stderr=subprocess.STDOUT,
                creationflags=subprocess.CREATE_NO_WINDOW,
                check=True,
            )
        assert hashlib.sha256(STUDIO.read_bytes()).digest() == before
        assert pc.studio_packages() == audit["packages"]
        info = json.loads((folder / "motion.json").read_bytes())
        assert info["status"] == "OK" and info["frames"] == total
        marks = [";FFMETADATA1", "title=TheGenie • Unmatched"]
        t = 0
        for key in ORDER:
            end = t + audit["frames_at_24fps"][key]
            name = "WalkCycle" if key == "Walk" else key
            marks.extend(["[CHAPTER]", f"TIMEBASE=1/{FPS}", f"START={t}", f"END={end}", f"title={name}"])
            t = end
        meta = folder / "clips.ffmeta"
        meta.write_text("\n".join(marks) + "\n", encoding="utf8")
        temp_movie = folder / OUTPUT.name
        with subprocess.Popen(
            [
                "ffmpeg",
                "-loglevel",
                "error",
                "-f",
                "rawvideo",
                "-pix_fmt",
                "rgb24",
                "-s:v",
                "2560x1440",
                "-framerate",
                str(FPS),
                "-i",
                "pipe:0",
                "-i",
                meta,
                "-map_metadata",
                "1",
                "-map_chapters",
                "1",
                "-an",
                "-vf",
                "scale=1920:1080:flags=lanczos:out_color_matrix=bt709,format=yuv420p",
                "-c:v",
                "libx264",
                "-threads",
                "6",
                "-preset",
                "slow",
                "-crf",
                "15",
                "-color_primaries",
                "bt709",
                "-color_trc",
                "bt709",
                "-colorspace",
                "bt709",
                "-movflags",
                "+faststart",
                temp_movie,
            ],
            stdin=subprocess.PIPE,
            creationflags=subprocess.CREATE_NO_WINDOW,
        ) as encoder:
            # Read the exact UE render target size. Passing the pixels
            # avoids a decoder reading padding bytes after the IEND chunk.
            with encoder.stdin as pipe:
                for i in range(total):
                    with Image.open(folder / f"frame-{i:04d}.png") as shot:
                        assert shot.size == (2560, 1440)
                        pipe.write(shot.convert("RGB").tobytes())
        if encoder.returncode != 0:
            raise RuntimeError(f"ffmpeg exit {encoder.returncode}")
        stream = json.loads(
            subprocess.check_output(
                [
                    "ffprobe",
                    "-v",
                    "error",
                    "-select_streams",
                    "v:0",
                    "-count_frames",
                    "-show_entries",
                    "stream=width,height,nb_read_frames,r_frame_rate",
                    "-show_chapters",
                    "-of",
                    "json",
                    temp_movie,
                ]
            )
        )
        (video,) = stream["streams"]
        assert [video["width"], video["height"], int(video["nb_read_frames"]), video["r_frame_rate"]] == [
            1920,
            1080,
            total,
            "24/1",
        ]
        assert len(stream["chapters"]) == len(ORDER)
        assert [c["tags"]["title"] for c in stream["chapters"]] == [
            "WalkCycle" if k == "Walk" else k for k in ORDER
        ]
        temp_movie.replace(OUTPUT)
        info.update(
            path=OUTPUT.relative_to(pc.BASE).as_posix(),
            engine=audit["engine"],
            clips=audit["frames_at_24fps"],
            video=video,
            packages_sha256=audit["packages"]["sha256"],
            pose_reference_sha256=audit["motion_readback"]["sha256"],
            sha256=hashlib.sha256(OUTPUT.read_bytes()).hexdigest(),
            skins=[s["id"] for s in pc.SPEC["skins"]],
            studio_unchanged=True,
        )
        (pc.WORK / "motion_preview_audit.json").write_text(json.dumps(info, indent=2), encoding="utf8")
        print(info, OUTPUT)


if __name__ == "__main__":
    if "THEGENIE_CLIP_DIR" in os.environ:
        in_editor(Path(os.environ["THEGENIE_CLIP_DIR"]))
    else:
        record()
