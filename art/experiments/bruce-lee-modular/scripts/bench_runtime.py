"""Additional S08 -game integration test. Exercise each outfit in an independent game process."""

import os
import re
import subprocess
import sys
import time
import json

from PIL import Image
from ensemble import CLIPS, ROOT, SPEC, SKINS
from verify_delivery import WORK, REPO, digest, package_digest, read, require, sources

FIXTURE = REPO / "unreal/Unmatched/Config/Bench/S08BenchMarmoreal-BruceLee.json"
ENTRY = REPO / "tools/art/render/live_tune.py"
FRAMES = {
    "Idle": 15,
    "Walk": 6,
    "LungeAttack": 7,
    "HitReact": 4,
    "DefenseBlock": 10,
    "DeathSettle": 29,
    "Victory": 25,
}
VIEW = "K2x5"


def wait_for_editor():
    # The actual bench invocation is serialized with the shared live_tune GPU token.
    command = """@(Get-CimInstance Win32_Process -Filter "Name='UnrealEditor.exe' OR Name='UnrealEditor-Cmd.exe'").Count"""
    while True:
        n = subprocess.check_output(
            ["powershell.exe", "-NoProfile", "-Command", command], creationflags=subprocess.CREATE_NO_WINDOW
        )
        if int(n) < 3:
            return
        time.sleep(3)


def launch(folder, skin):
    user = folder / "User"
    user.mkdir(parents=True)
    flags = [
        "-BenchShotDelay=0",
        "-S08ModularNextLevel",
        f"-BenchModularSkin=BruceLee:{skin}",
        "-BenchClipPoseFighter=BruceLee",
        "-BenchClipPose=" + ";".join(f"{k}@{f}" for k, f in FRAMES.items()),
        "-nop4",
        "-NoLiveCoding",
        "-NoAssetRegistryCacheWrite",
        "-NoAutoSave",
        "-NoRestoreOpenAssets",
        "-DisablePlugins=ModelContextProtocol,AIAssistant",
        f"-UserDir={user}",
    ]
    args = [
        sys.executable,
        str(ENTRY),
        "bench",
        "--map",
        "marmoreal",
        "--fixture",
        FIXTURE.name,
        "--views",
        VIEW,
        "--out",
        str(folder),
        "--bench-warmup",
        "9",
        "--bench-settle",
        "1",
        "--bench-measure",
        "0.5",
    ]
    args.extend("--extra=" + f for f in flags)
    print("S08 game", skin, folder, flush=True)
    wait_for_editor()
    subprocess.run(
        args,
        check=True,
        cwd=REPO,
        env={**os.environ, "UE_SKIP_UBT_SDK_SETUP": "1"},
        creationflags=subprocess.CREATE_NO_WINDOW,
    )


def check_run(folder, skin, who, scale, view=VIEW):
    trace = folder / "bench.trace.log"
    raw = trace.read_text(encoding="utf-8-sig")
    require(
        "BENCH done" in raw and "BENCH FAILED" not in raw and "clippose error" not in raw,
        "S08 bench did not finish",
    )
    require(f"modular unavailable fighter={who}" not in raw, "Fell back to the legacy character")
    hero = re.escape(who)
    summary = re.search(
        rf"ARTPREVIEW heroesV2 fighter={hero} modular=1 skin={skin} parts=(\d+) props=(\d+) yaw=([-.\d]+) scale=([\d.]+) clips=(\d+)/7 budget=([\d.]+)",
        raw,
    )
    require(summary is not None, f"Missing modular actor {who} {skin}")
    parts, props, yaw, read_scale, clips, budget = summary.groups()
    require(int(parts) == 8 and int(props) == 0 and int(clips) == 7, "Runtime equipment or clips")
    require(
        abs(float(read_scale) - scale) < 0.0001 and abs(float(budget) - SPEC["budgetUU"]) < 0.051,
        "Actor scale",
    )
    results = {}
    lengths = read(WORK / "ue5_qa_audit.json")["clips"]
    bounds = re.compile(
        rf"ARTPREVIEW figrect fighter={hero} view={re.escape(view)} x=(-?\d+) y=(-?\d+) w=(\d+) h=(\d+)"
    )
    for key, frame in FRAMES.items():
        match = re.search(
            rf"ARTPREVIEW clippose fighter={hero} clip={key} frame={frame} t=([\d.]+) len=([\d.]+) rootDeltaUU=([-.\d]+)",
            raw,
        )
        require(match is not None, "Pose missing " + key)
        t, seconds, motion = map(float, match.groups())
        label = "WalkCycle" if key == "Walk" else key
        require(
            abs(t - frame / 24) < 0.001
            and abs(seconds - lengths[label]["duration"]) < 0.001
            and abs(motion) < 0.01,
            f"Pose mismatch {key} {match.group(0)}",
        )
        # Match the rectangle of this pose, never another fighter or the next view.
        pose_log = raw[match.end() :].partition(f"ARTPREVIEW clippose fighter={who} ")[0]
        rect = bounds.search(pose_log)
        require(rect is not None, "Missing bounds " + key)
        x, y, w, h = map(int, rect.groups())
        require(
            x >= 0 and y >= 0 and w > 10 and h > 10 and x + w <= 1920 and y + h <= 1080,
            "Fighter outside the game frame " + key,
        )
        path = folder / f"bench-{view}-{key}-f{frame:02d}-1920x1080.png"
        with Image.open(path) as image:
            require(image.size == (1920, 1080) and path.stat().st_size > 50000, path.name)
            image.verify()
        results[label] = {
            "frame": frame,
            "time": t,
            "duration": seconds,
            "root_delta_uu": motion,
            "actor_rect_px": [x, y, w, h],
            "screenshot": path.name,
            "sha256": digest(path),
        }
    require(len({p["sha256"] for p in results.values()}) == len(CLIPS), "Duplicate captures")
    return {
        "skin": skin,
        "parts": int(parts),
        "props": int(props),
        "yaw": float(yaw),
        "scale": float(read_scale),
        "budget": float(budget),
        "poses": results,
        "trace_sha256": digest(trace),
    }


def main():
    shots = sources()
    state = json.loads(read(FIXTURE)["raw"]["data"]["gameState"]["state"])
    (who,) = [r["id"] for r in state["fighters"] if r["name"] == SPEC["fighter_name"] and r["type"] == "HERO"]
    board = (ROOT / "contract/board_manifest.json").exists()
    config = WORK / ("board_runtime.json" if board else "modular.json")
    binding = digest(config)
    qa = read(WORK / "ue5_qa_audit.json")
    evidence = WORK / ("board_unreal.json" if board else "ue5_qa_audit.json")
    root = ROOT / "scratch/bench" / digest(evidence)[:12]
    scale = read(evidence)["scale"] if board else qa["board"]["scale"]
    report = {
        "hero": SPEC["hero_key"],
        "status": "RUNNING",
        "game": "UE 5.9 -game, S08FlowGameMode",
        "fixture": FIXTURE.name,
        "fixture_sha256": digest(FIXTURE),
        "fighter": who,
        "view": VIEW,
        "modular_sha256": binding,
        "package_digest": package_digest(qa),
        "capture_folder": root.relative_to(ROOT).as_posix(),
        "skins": {},
    }
    for skin in SKINS:
        folder = root / skin
        if not (folder / "exit.txt").exists():
            launch(folder, skin)
        require((folder / "exit.txt").read_text().startswith("exit=0 "), "Game process failed")
        report["skins"][skin] = check_run(folder, skin, who, scale)
        print("Checked all 7 poses", skin, flush=True)
    require(sources() == shots and digest(config) == binding, "Changed during test")
    hashes = {p["sha256"] for actor in report["skins"].values() for p in actor["poses"].values()}
    require(len(hashes) == len(SKINS) * len(CLIPS), "Duplicate game shots across outfits")
    report["status"] = "PASS"
    if board:
        report["board_unreal_sha256"] = digest(evidence)
    (WORK / ("board_bench.json" if board else "bench_runtime.json")).write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf8"
    )
    print("S08 game benchmark verified", flush=True)


if __name__ == "__main__":
    main()
