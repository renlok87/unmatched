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


def verify_trace(out, tag, trace):
    board, skin, poses, effect = RUNS[tag]
    run = out / tag
    cmd = (run / "cmdline.txt").read_text("utf-8-sig")
    need("Unmatched.exe" in cmd and "UnrealEditor" not in cmd and "-Bench" in cmd, "Expected packaged game")
    need((run / "exit.txt").read_text().startswith("exit=0 ") and "BENCH done" in trace, tag)
    refused = [l for l in trace.splitlines() if "refused=map-image" in l or "keeping grey" in l]
    need(not refused, refused[0] if refused else board)
    fixture = REPO / "unreal/Unmatched/Config/Bench" / f"S08Bench{board}-Huntsman.json"
    board_id = json.loads(fixture.read_text("utf-8-sig"))["benchBoardId"]
    need(f"boardId={board_id} surface=map-image" in trace and "artFixture=0" in trace, board)
    need(f"profile={board.lower()}-original" in trace and "ARTLOOK art=1 source=default heroes=v2" in trace, board)
    need("heroesV2 summary fighters=6 mapped=6 v2=6" in trace, "Missing figure")
    fighter_lines = "\n".join(t for t in trace.splitlines() if f"fighter={FIGHTER} " in t)
    need("missing=1" not in fighter_lines and "fallback=" not in fighter_lines, "Unintended fallback")
    need(
        any(
            "team ring fighter=" in line and "team=P2" in line and "shown=1" in line and "blockout=0" in line
            for line in fighter_lines.splitlines()
        ),
        "Team ring",
    )
    if skin:
        capsule = re.search(
            rf"click capsule fighter={FIGHTER} mesh=SK_Huntsman_Body_Board physicsAsset=1 radius=([\d.]+) halfHeight=([\d.]+) top=([\d.]+) bodyCollision=0",
            fighter_lines,
        )
        need(capsule, "Click capsule")
        radius, half_height, top = map(float, capsule.groups())
        need(
            0 < radius <= half_height and abs(top - 72) < 0.1 and abs(top - 2 * half_height) < 0.1, "Capsule bounds"
        )
        # The concept scene uses 5.5 lux. Both original boards without the concept sheet use 7 lux.
        base_lux = 5.5 if board == "Marmoreal" and "envVariant=concept:ok" in trace else 7.0
        need(
            any(
                "hero-light rig" in l
                and "channel=1" in l
                and "pedestal=0" in l
                and f"key={base_lux * 3:.2f}lux" in l
                for l in fighter_lines.splitlines()
            ),
            "Character light",
        )
        need(f"modular=1 skin={skin} parts=12 props=1" in fighter_lines and "clips=7/7" in fighter_lines, skin)
        need("cap=15" in fighter_lines, "Rest angle")
        need(f"modular skin fighter={FIGHTER} hero=Huntsman skin={skin}" in fighter_lines, "Wardrobe")
    else:
        need("modular=1" not in fighter_lines and "asset=AM_Huntsman_Idle" in fighter_lines, "Legacy figure")
    if effect == "ash":
        need(
            any(
                "FX bench spawn mode=ash" in l and "progress=0.50 mic=1" in l and "result=spawned" in l
                for l in fighter_lines.splitlines()
            ),
            "Ash effect",
        )
    if effect in ("hit", "hover"):
        need(
            "FX bench channels" in fighter_lines
            and ("flash=1.00" if effect == "hit" else "rim=0.60") in fighter_lines,
            effect,
        )
    checks = {}
    for clip, frame in poses.items():
        asset = "WalkCycle" if clip == "Walk" else clip
        if skin:
            need(f"asset=Anim_Huntsman_{asset} " in fighter_lines, asset)
        pose = re.search(
            rf"clippose fighter={FIGHTER} clip={clip} frame={frame} t=([\d.]+) len=([\d.]+) rootDeltaUU=([\d.]+)",
            fighter_lines,
        )
        need(pose, clip)
        time, seconds, drift = map(float, pose.groups())
        need(abs(time - frame / 24) < 0.001 and drift < 0.01, pose.group())
        if skin:
            need(abs(seconds - DURATIONS[asset]["frames"] / 24) < 0.001, pose.group())
        for view in views(tag):
            file = run / name(clip, frame, view)
            saved = re.search(
                rf"SHOT captured file={re.escape(file.name)} frame=\d+ px=1920x1080 sha256=(\w+) order=BGRA saved=1",
                trace,
            )
            need(saved, file)
            with Image.open(file) as image:
                need(image.size == (1920, 1080), file)
                pixels = image.convert("RGBA").tobytes("raw", "BGRA")
                need(hashlib.sha256(pixels).hexdigest() == saved.group(1), file)
            checks[file.name] = saved.group(1)
    need(len(set(checks.values())) == len(checks), "Repeated frame")
    need(
        trace.count("RENDER tag=SHOT") >= len(checks)
        and all("reference=1" in l for l in trace.splitlines() if "RENDER tag=SHOT" in l),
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
