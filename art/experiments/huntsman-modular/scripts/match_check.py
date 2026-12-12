"""Capture and check Huntsman in the packaged Development client, independent of the authoring scenes."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFont


BASE = Path(__file__).resolve().parents[1]
REPO = BASE.parents[2]
BENCH = REPO / "tools/art/render/live_tune.py"
FIGHTER = "f-1-sk0"
K2 = "K2x2.5"
POSES = dict(Idle=15, Walk=6, LungeAttack=7, HitReact=5, DefenseBlock=11, DeathSettle=30, Victory=18)
DURATIONS = json.loads((BASE / "contract/character_breakdown.json").read_text("utf-8-sig"))["animation_library"][
    "clips"
]
RUNS = {
    "forest": ("Marmoreal", "classic", POSES, None),
    "winter": ("Sarpedon", "winter_wolf", POSES, None),
    "hearth": ("Marmoreal", "camp_hatless", {"Idle": 15, "Victory": 18}, "hover"),
    "contact": ("Marmoreal", "classic", {"HitReact": 5}, "hit"),
    "ash": ("Marmoreal", "classic", {"DeathSettle": 31}, "ash"),
    "legacy": ("Marmoreal", None, {"Idle": 15}, None),
}


def views(tag):
    return ["K1", K2] if tag in ("forest", "winter") else [K2]


def capture(out, tag):
    board, skin, poses, effect = RUNS[tag]
    run = out / tag
    if run.exists() and any(run.iterdir()):
        raise FileExistsError(f"Choose a new capture directory, already populated: {run}")
    extra = [
        "-NoLiveCoding",
        "-DisablePlugins=ModelContextProtocol",
        f"-BenchFocusFighter={FIGHTER}",
        "-BenchClipPoseFighter=Huntsman",
        "-BenchClipPose=" + ";".join(f"{k}@{v}" for k, v in poses.items()),
    ]
    if skin:
        extra.extend(["-S08ModularNextLevel", f"-BenchModularSkin=Huntsman:{skin}"])
    else:
        extra.append("-S08ModularLegacy")
    if effect:
        extra.append(f"-BenchFx={effect},{FIGHTER}" + (",200" if effect == "ash" else ""))
    cmd = [
        sys.executable,
        "-B",
        str(BENCH),
        "bench",
        "--packaged",
        "--map",
        board.lower(),
        "--fixture",
        f"S08Bench{board}-Huntsman.json",
        "--views",
        "+".join(views(tag)),
        "--out",
        str(run),
        "--bench-warmup",
        "20",
        "--bench-settle",
        "3",
        "--bench-measure",
        "3",
    ]
    subprocess.run(cmd + ["--extra=" + a for a in extra], cwd=REPO, check=True)


def name(clip, frame, view=K2):
    return f"bench-{view}-{clip}-f{frame:02d}-1920x1080.png"


def need(test, detail):
    if not test:
        raise ValueError(detail)


def verify(out, tag):
    return verify_trace(out, tag, (out / tag / "bench.trace.log").read_text("utf-8-sig"))


def fields(line, *tokens):
    # Match whole tokens. Prefix checks used to accept props=11 as props=1.
    values = line.split()
    if not set(tokens).issubset(values):
        return False
    # Hero-light logs use key= and rim= both for illuminance and for a
    # position tuple. Only the scalar values belong to the fields tested here.
    names = [
        value.partition("=")[0] for value in values if "=" in value and not value.startswith(("key=(", "rim=("))
    ]
    return all(names.count(t.partition("=")[0]) == 1 for t in tokens if "=" in t)


def verify_trace(out, tag, trace):
    board, skin, poses, effect = RUNS[tag]
    run = out / tag
    cmd = (run / "cmdline.txt").read_text("utf-8-sig")
    flags = cmd.replace('"', "").split()
    expected_poses = ";".join(f"{key}@{frame}" for key, frame in poses.items())
    need("Unmatched.exe" in cmd and "UnrealEditor" not in cmd and "-Bench" in flags, "Expected packaged game")
    need(
        f"-BenchFocusFighter={FIGHTER}" in flags
        and "-BenchClipPoseFighter=Huntsman" in flags
        and f"-BenchClipPose={expected_poses}" in flags
        and "-BenchViews=" + "+".join(views(tag)) in flags,
        "Bench inputs",
    )
    if skin:
        need(
            "-S08ModularNextLevel" in flags
            and "-S08ModularLegacy" not in flags
            and f"-BenchModularSkin=Huntsman:{skin}" in flags,
            "Bench skin",
        )
    else:
        need("-S08ModularLegacy" in flags and "-S08ModularNextLevel" not in flags, "Legacy command")
    lines = trace.splitlines()

    def events(prefix):
        return [line for line in lines if (" " + prefix + " ") in (" " + line + " ")]

    def event(prefix, *tokens):
        return any(fields(line, *tokens) for line in events(prefix))

    done = events("BENCH done")
    need(
        (run / "exit.txt").read_text().startswith("exit=0 ")
        and len(done) == 1
        and fields(done[0], f"views={len(views(tag))}", f"poses={len(poses)}"),
        "Incomplete or repeated bench",
    )
    need(
        event("BENCH clip-pose", f"views={len(views(tag))}", f"poses={len(poses)}", f"fighter={FIGHTER}"),
        "Pose request",
    )
    refused = [l for l in lines if "refused=map-image" in l or "keeping grey" in l or "clippose error=" in l]
    need(not refused, refused[0] if refused else board)
    fixture = REPO / "unreal/Unmatched/Config/Bench" / f"S08Bench{board}-Huntsman.json"
    board_id = json.loads(fixture.read_text("utf-8-sig"))["benchBoardId"]
    need(
        event(
            "ARTPREVIEW board",
            f"boardId={board_id}",
            "surface=map-image",
            "artFixture=0",
            f"profile={board.lower()}-original",
        ),
        board,
    )
    need(event("ARTLOOK", "art=1", "source=default", "heroes=v2"), board)
    need(event("heroesV2 summary", "fighters=6", "mapped=6", "v2=6"), "Missing figure")
    fighter = f"fighter={FIGHTER}"
    fighter_lines = "\n".join(t for t in lines if fields(t, fighter))
    need("missing=1" not in fighter_lines and "fallback=" not in fighter_lines, "Unintended fallback")
    need(event("team ring", fighter, "team=P2", "shown=1", "blockout=0"), "Team ring")
    if skin:
        capsule = re.search(
            rf"click capsule fighter={FIGHTER} mesh=SK_Huntsman_Body_Board physicsAsset=1 radius=([\d.]+) halfHeight=([\d.]+) top=([\d.]+) bodyCollision=0(?:\s|$)",
            fighter_lines,
        )
        need(capsule, "Click capsule")
        radius, half_height, top = map(float, capsule.groups())
        need(
            14 <= radius <= 22
            and radius <= half_height
            and abs(top - 72) < 0.1
            and abs(top - 2 * half_height) < 0.1,
            "Capsule bounds",
        )
        base_lux = 5.5 if board == "Marmoreal" and "envVariant=concept:ok" in trace else 7.0
        need(
            event("hero-light rig", fighter, "channel=1", "pedestal=0", f"key={base_lux * 3:.2f}lux"),
            "Character light",
        )
        need(
            event(
                "ARTPREVIEW heroesV2",
                fighter,
                "modular=1",
                f"skin={skin}",
                "parts=12",
                "props=1",
                "clips=7/7",
                "budget=72.0",
            ),
            skin,
        )
        facing = re.search(
            rf"FACING fighter={FIGHTER} [^\n]*?rest=(-?\d+) cam=(-?\d+) off=(-?\d+) [^\n]*?cap=15(?:\s|$)",
            fighter_lines,
        )
        need(facing, "Rest angle")
        rest, cam, off = map(int, facing.groups())
        distance = abs((rest - cam + 180) % 360 - 180)
        need(abs(off) <= 15 and abs(distance - abs(off)) <= 1, "Rest angle")
        need(event("modular skin", fighter, "hero=Huntsman", f"skin={skin}"), "Wardrobe")
    else:
        need(
            "modular=1" not in fighter_lines
            and event("ARTPREVIEW anim", fighter, "clip=Idle", "asset=AM_Huntsman_Idle"),
            "Legacy figure",
        )
    if effect == "ash":
        need(event("FX bench spawn", fighter, "mode=ash", "progress=0.50", "mic=1", "result=spawned"), "Ash effect")
    if effect in ("hit", "hover"):
        need(event("FX bench channels", fighter, "flash=1.00" if effect == "hit" else "rim=0.60"), effect)
    checks = {}
    # The spawn event can name the right asset before the bench requests a
    # different pose. Only the last animation bound before each hold is active.
    batch = trace.partition("BENCH clip-pose poses=")[2].partition("BENCH done ")[0]
    need(batch and trace.count("BENCH clip-pose poses=") == 1, "Mixed pose requests")
    holds = list(re.finditer(rf"ARTPREVIEW clippose fighter={FIGHTER} [^\n]+", batch))
    need(len(holds) == len(poses), "Unexpected pose count")
    previous = 0
    for index, (clip, frame) in enumerate(poses.items()):
        asset = "WalkCycle" if clip == "Walk" else clip
        held = holds[index]
        prior = batch[previous : held.start()]
        bound = [line for line in prior.splitlines() if f"ARTPREVIEW anim {fighter} " in line]
        label = f"Anim_Huntsman_{asset}" if skin else "AM_Huntsman_Idle"
        need(bound and fields(bound[-1], f"clip={clip}", f"asset={label}"), asset)
        previous = held.end()
        stop = holds[index + 1].start() if index + 1 < len(holds) else len(batch)
        window = batch[previous:stop]
        cameras = list(re.finditer(r"BENCH measure view=(\S+) ", window))
        need([m.group(1) for m in cameras] == views(tag), f"Wrong camera for {clip}")
        pose = re.search(
            rf"clippose fighter={FIGHTER} clip={clip} frame={frame} t=([\d.]+) len=([\d.]+) rootDeltaUU=([\d.]+)(?:\s|$)",
            held.group(),
        )
        need(pose, clip)
        time, seconds, drift = map(float, pose.groups())
        need(abs(time - frame / 24) < 0.001 and drift < 0.01, pose.group())
        if skin:
            need(abs(seconds - DURATIONS[asset]["frames"] / 24) < 0.001, pose.group())
        # Each screenshot must follow its camera measurement and render.
        # The next animation binding ends the hold even before the next pose.
        next_anim = window.find(f"ARTPREVIEW anim {fighter} ")
        end = next_anim if next_anim >= 0 else len(window)
        for i, camera in enumerate(cameras):
            file = run / name(clip, frame, camera.group(1))
            limit = min(end, cameras[i + 1].start()) if i + 1 < len(cameras) else end
            sample = window[camera.end() : limit]
            before, marker, rendered = sample.partition("RENDER tag=SHOT ")
            need(marker and "SHOT captured" not in before, file)
            saved = re.findall(
                rf"SHOT captured file={re.escape(file.name)} frame=\d+ px=1920x1080 sha256=([a-f0-9]{{64}}) order=BGRA saved=1(?=\s|$)",
                rendered,
            )
            need(len(saved) == 1, file)
            with Image.open(file) as image:
                need(image.size == (1920, 1080), file)
                pixels = image.convert("RGBA").tobytes("raw", "BGRA")
                need(hashlib.sha256(pixels).hexdigest() == saved[0], file)
            checks[file.name] = saved[0]
    need(len(set(checks.values())) == len(checks), "Repeated frame")
    shots = events("RENDER tag=SHOT")
    need(
        len(shots) == len(checks) == len(events("SHOT captured"))
        and all(fields(l, "rhi=D3D12", "featureLevel=SM6", "viewport=1920x1080", "reference=1") for l in shots),
        "Render profile",
    )
    return dict(board=board, boardId=board_id, skin=skin, fx=effect, poses=poses, frames_bgra_sha256=checks)


def sheet(out):
    # Native 1:1 crops. The scene and frame hashes are validated before this inspection page is composed.
    fontdir = Path("C:/Windows/Fonts")
    title = ImageFont.truetype(str(fontdir / "georgia.ttf"), 38)
    face = ImageFont.truetype(str(fontdir / "seguisb.ttf"), 21)
    small = ImageFont.truetype(str(fontdir / "segoeui.ttf"), 16)
    labels = {
        "Idle": "Стойка",
        "Walk": "Шаг",
        "LungeAttack": "Контакт",
        "HitReact": "Урон",
        "DefenseBlock": "Блок",
        "DeathSettle": "Падение",
        "Victory": "Победа",
    }
    cells = [("forest", k, v, "Лес") for k, v in labels.items()]
    cells.extend(
        [
            ("winter", "Idle", "Зима", "Стойка"),
            ("hearth", "Victory", "Привал", "Выбор"),
            ("contact", "HitReact", "Вспышка", "Урон"),
            ("ash", "DeathSettle", "Растворение", "50 %"),
            ("legacy", "Idle", "Обычная фигура", "Next Level выкл."),
        ]
    )
    w, height = 360, 338
    sheet = Image.new("RGB", (4 * (w + 16) + 48, 3 * (height + 72) + 118), "#151c1b")
    pen = ImageDraw.Draw(sheet)
    pen.text((32, 23), "Охотник", font=title, fill="#f7f0da")
    pen.text(
        (32, 77),
        "UE 5.9   /   24 кадра в секунду   /   камера ×2,5   /   фрагменты в исходном масштабе",
        font=small,
        fill="#bbc9bb",
    )
    pen.text((sheet.width - 32, 40), "MARMOREAL     +     SARPEDON", anchor="ra", font=face, fill="#d2b583")
    for i, (tag, clip, label, caption) in enumerate(cells):
        frame = RUNS[tag][2][clip]
        x, y = 32 + (i % 4) * (w + 16), 116 + (i // 4) * (height + 72)
        with Image.open(out / tag / name(clip, frame)) as src:
            sheet.paste(
                src.convert("RGB").crop((960 - w // 2, 506 - height // 2, 960 + w // 2, 506 + height // 2)), (x, y)
            )
        pen.text((x, y + height + 8), label, font=face, fill="#f7f0da")
        note = f"{caption}  ·  {frame:02d}" if tag != "legacy" else caption
        pen.text((x + w, y + height + 13), note, font=small, anchor="ra", fill="#d2b583")
    sheet.save(out / "poses.png")

    boards = Image.new("RGB", (2000, 724), "#151c1b")
    pen = ImageDraw.Draw(boards)
    pen.text((32, 19), "Охотник на поле", font=title, fill="#f7f0da")
    pen.text(
        (1968, 39),
        "UE 5.9     /     1920 × 1080     /     ОБЩИЙ ПЛАН     /     МАСШТАБ 50 %",
        anchor="ra",
        font=small,
        fill="#bbc9bb",
    )
    for index, (tag, look) in enumerate((("forest", "Лес"), ("winter", "Зима"))):
        x = 32 + 976 * index
        with Image.open(out / tag / name("Idle", POSES["Idle"], "K1")) as image:
            boards.paste(image.convert("RGB").resize((960, 540), Image.Resampling.LANCZOS), (x, 94))
        pen.text((x, 651), RUNS[tag][0], font=face, fill="#f7f0da")
        pen.text((x + 960, 653), f"{look}    /    Стойка, кадр 15", anchor="ra", font=face, fill="#d2b583")
    boards.save(out / "fields.png")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    p.add_argument(
        "--capture", nargs="+", choices=list(RUNS), help="Capture named runs. Omit to verify all existing runs."
    )
    args = p.parse_args()
    out = args.out.resolve()
    report = {}
    for tag in args.capture or RUNS:
        if args.capture:
            capture(out, tag)
        report[tag] = verify(out, tag)
        print(tag, len(report[tag]["frames_bgra_sha256"]), "frames verified", flush=True)
    if set(report) == set(RUNS):
        sheet(out)
        (out / "captures.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
