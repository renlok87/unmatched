"""Encode and verify a local 1080p inspection reel from the unmodified live animation frames."""

import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageStat

BASE = Path(__file__).resolve().parents[1]
BOARD = os.environ.get("H17_BOARD_REEL") == "1"
SCRATCH = BASE / ("scratch/board" if BOARD else "scratch")
OUT = BASE / ("export/board" if BOARD else "export") / "huntsman_motion.mp4"
FRAMES = SCRATCH / "reel"


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def track(data, clips):
    # A loop has coincident endpoints. Hold the two terminal poses briefly
    # so that both silhouettes can be checked before the following cut.
    result = []
    timeline = []
    for name in data["clips"]:
        length = clips[name]["frames"]
        keys = [FRAMES / f"{name}_{i:03d}.png" for i in range(length + 1)]
        samples = []
        for p in keys:
            with Image.open(p) as img:
                assert list(img.size) == data["resolution"]
                small = img.convert("RGB").resize((144, 81), Image.Resampling.BOX)
                if min(ImageStat.Stat(small).stddev) < 6.0:
                    raise ValueError(f"Blank capture {p}")
                samples.append(small.tobytes())
        different = len(set(samples))
        if different < length * 0.60:
            raise ValueError(f"Stale or frozen pose in {name} ({different})")
        shown = keys[:-1] * (2 if name == "WalkCycle" else 1)
        if name in ("DeathSettle", "Victory"):
            shown += keys[-1:] * 12
        timeline.append(
            dict(name=name, from_frame=len(result), duration=len(shown), captured=len(keys), distinct=different)
        )
        result += shown
    return result, timeline


def titles(cuts):
    # Type is confined to the free margin. No corrections to the figure or its light.
    filters = ["scale=1920:1080:flags=lanczos:out_color_matrix=bt709", "setsar=1"]

    def label(text, font, x, y, size, color="eee8db", start=None, end=None):
        name = Path(os.environ["WINDIR"]) / "Fonts" / font
        if not name.is_file():
            raise FileNotFoundError(name)
        path = name.as_posix().replace(":", "\\:")
        value = (
            f"drawtext=fontfile='{path}':text='{text}':x={x}:y={y}:fontsize={size}:"
            f"fontcolor=0x{color}:shadowx=1:shadowy=2:shadowcolor=black@0.38"
        )
        if start is not None:
            value += f":enable='between(n,{start},{end})'"
        filters.append(value)

    label("17", "georgia.ttf", 62, 31, 36, "d7bb86")
    label("HUNTSMAN", "georgia.ttf", 119, 31, 36)
    if BOARD:
        label("GAME LOD0", "seguisb.ttf", 382, 38, 21, "d7bb86")
    for i, cut in enumerate(cuts, 1):
        start = cut["from_frame"]
        end = start + cut["duration"] - 1
        label(f"{i:02d}    /    {cut['name']}", "seguisb.ttf", "w-tw-62", 33, 30, "ebdcc1", start, end)
    for text, center in [("Hearth / Uncapped", 376), ("Forest Woodsman", 960), ("Winter Stalker", 1544)]:
        label(text, "seguisb.ttf", str(center) + "-tw/2", 1016, 24)
    return ",".join(filters)


def main():
    data = json.loads((SCRATCH / "motion_frames.json").read_text())
    if data["status"] != "OK" or data["max_attachment_error_cm"] > 0.001:
        raise RuntimeError(data)
    if BOARD:
        assert data["board_meshes"] == json.loads((BASE / "contract/board_manifest.json").read_text())["meshes"]
        assert data["board_packages"] == json.loads((BASE / "work/board_unreal.json").read_text())["delivery"]
    assert data["master_sha256"] == digest(BASE / "work/huntsman_dressed_master.blend")
    assert data["showcase_sha256"] == digest(
        BASE.parents[2] / "unreal/Unmatched/Content/Experiments/HuntsmanModular/L_HuntsmanModularShowcase.umap"
    )
    raw = json.loads((BASE / "work/animation_metrics.json").read_text())["clips"]
    assert data["count"] == sum(v["samples"] for v in raw.values()) == 215
    frames, cuts = track(data, raw)
    for name in ("ffmpeg", "ffprobe"):
        if not shutil.which(name):
            raise FileNotFoundError(name)
    with tempfile.TemporaryDirectory(dir=SCRATCH) as tmp:
        movie = Path(tmp) / OUT.name
        args = [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-threads",
            "3",
            "-f",
            "rawvideo",
            "-framerate",
            "24",
            "-pixel_format",
            "rgb24",
            "-video_size",
            "x".join(map(str, data["resolution"])),
            "-i",
            "pipe:0",
            "-an",
            "-filter_threads",
            "4",
            "-vf",
            titles(cuts),
            "-c:v",
            "libx264",
            "-threads",
            "6",
            "-pix_fmt",
            "yuv420p",
            "-preset",
            "medium",
            "-crf",
            "15",
            "-colorspace",
            "bt709",
            "-color_primaries",
            "bt709",
            "-color_trc",
            "bt709",
            "-movflags",
            "+faststart",
            "-metadata",
            "title=17 Huntsman / Unmatched / UE 5.9",
            str(movie),
        ]
        with subprocess.Popen(args, stdin=subprocess.PIPE) as proc:
            for frame in frames:
                # SceneCapture pads the memory buffer after IEND. Decode only the pixel plane.
                with Image.open(frame) as image:
                    proc.stdin.write(image.convert("RGB").tobytes())
            proc.stdin.close()
            if proc.wait():
                raise RuntimeError("Video encode failed")
        check = json.loads(
            subprocess.check_output(
                [
                    "ffprobe",
                    "-v",
                    "error",
                    "-select_streams",
                    "v:0",
                    "-count_frames",
                    "-show_entries",
                    "stream=width,height,codec_name,pix_fmt,avg_frame_rate,nb_read_frames,duration",
                    "-of",
                    "json",
                    str(movie),
                ]
            )
        )["streams"][0]
        assert check["avg_frame_rate"] == "24/1" and int(check["nb_read_frames"]) == len(frames)
        assert (check["width"], check["height"], check["codec_name"]) == (1920, 1080, "h264")
        os.replace(movie, OUT)
    data.update(movie=OUT.name, stream=check, sha256=digest(OUT), timeline=cuts)
    (BASE / ("work/board_motion.json" if BOARD else "work/motion_preview.json")).write_text(
        json.dumps(data, indent=2) + "\n", encoding="utf-8"
    )
    print(OUT, check)


if __name__ == "__main__":
    main()
