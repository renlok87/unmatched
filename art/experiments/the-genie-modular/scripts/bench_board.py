"""Run all three Genie kits through the shipped client's modular renderer."""

import sys
import hashlib
import shutil
import re
import json
from pathlib import Path

import thegenie_contract as pc

sys.path.insert(0, str(pc.ROOT / "tools/art/render"))
import live_tune

POSES = "Idle@15;Walk@7;LungeAttack@7;HitReact@5;DefenseBlock@14;DeathSettle@34;Victory@21"
RUNS = {"classic": "Marmoreal", "moonlit": "Sarpedon", "ember": "Marmoreal"}


def solo(board):
    """Use the original map's positions and remove the template sidekick from the solo fighter's seat."""
    path = live_tune.BENCH_DIR / f"S08Bench{board}.json"
    doc = json.loads(path.read_bytes())
    doc["source"] = "The Genie solo rendering fixture derived from " + path.name
    doc["benchVariant"] = dict(
        key="TheGenie", base=path.name, heroName="The Genie", heroSlug="the-genie", recast=["f-1-hero"]
    )
    game = doc["raw"]["data"]["gameState"]
    state = json.loads(game["state"])
    (hero,) = [x for x in state["fighters"] if x["id"] == "f-1-hero"]
    assert hero["sidekickIds"] == ["f-1-sk0"]
    hero.update(
        name="The Genie", heroSlug="the-genie", hasSidekick=False, sidekickIds=[], attackType="ranged"
    )
    state["fighters"] = [x for x in state["fighters"] if x["id"] != "f-1-sk0"]
    state["players"][1]["fighterIds"] = ["f-1-hero"]
    game["state"] = json.dumps(state, separators=(",", ":"), ensure_ascii=False)
    assert len(state["fighters"]) == 5 and "f-1-sk0" not in game["state"]
    return json.dumps(doc, indent=1, ensure_ascii=False) + "\n"


def run(stage, skin, out):
    live_tune.STAGED_EXE = stage / "Unmatched.exe"
    live_tune.STAGED_UFS_MANIFEST = stage / "Manifest_UFSFiles_Win64.txt"
    board = RUNS[skin]
    file = out.parent / f"S08Bench{board}-TheGenie.json"
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(solo(board), encoding="utf8")
    variant = str(file)
    # Per-hero render fixtures live alongside the project. Models and the roster must come from the package.
    assert live_tune.resolve_fixture("packaged", board.lower(), variant)[1]["variant"] == "TheGenie"
    poses = POSES if skin != "ember" else "Idle@15;Victory@21"
    args = [
        "bench",
        "--packaged",
        "--map",
        board.lower(),
        "--fixture",
        variant,
        "--views",
        "K1+K2x2.5",
        "--out",
        str(out),
        "--bench-warmup",
        "20",
        "--bench-settle",
        "3",
        "--bench-measure",
        "3",
    ]
    args += [
        "--extra=" + flag
        for flag in (
            "-NoLiveCoding",
            "-DisablePlugins=ModelContextProtocol",
            "-BenchFocusFighter=f-1-hero",
            "-BenchClipPoseFighter=TheGenie",
            "-BenchClipPose=" + poses,
            "-S08ModularNextLevel",
            f"-BenchModularSkin=TheGenie:{skin}",
        )
    ]
    if out.exists():
        raise FileExistsError(out)
    if live_tune.main(args):
        raise RuntimeError(skin)


def check(skin, out):
    trace = (out / "bench.trace.log").read_text(encoding="utf-8-sig")
    hero = [line for line in trace.splitlines() if "fighter=f-1-hero " in line]
    assert not any("missing=1" in s or "fallback=" in s for s in hero)
    assert any(
        all(
            field in s
            for field in (
                "ARTPREVIEW heroesV2",
                "modular=1",
                f"skin={skin}",
                "parts=13",
                "props=2",
                "clips=7/7",
            )
        )
        for s in hero
    )
    assert any("mesh=SK_TheGenie_Body_Board physicsAsset=1" in s for s in hero)
    assert any(
        "surface=map-image" in s and f"profile={RUNS[skin].lower()}-original" in s for s in trace.splitlines()
    )
    assert "clippose error=" not in trace and "keeping grey" not in trace and "refused=map-image" not in trace
    assert "heroesV2 summary fighters=5 mapped=5 v2=5" in trace
    frames = sorted(out.glob("bench-K*.png"))
    assert len(frames) == (4 if skin == "ember" else 14) and all(f.stat().st_size > 200000 for f in frames)
    wanted = POSES if skin != "ember" else "Idle@15;Victory@21"
    expected = {
        f"bench-{view}-{pose}-f{int(frame):02d}-1920x1080.png"
        for view in ("K1", "K2x2.5")
        for pose, frame in (x.split("@") for x in wanted.split(";"))
    }
    assert {p.name for p in frames} == expected
    assert (out / "exit.txt").read_text().startswith("exit=0 ")
    hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in frames}
    assert len(set(hashes.values())) == len(expected)
    rates = [float(x) for x in re.findall(r"BENCH measure view=.*? fps=([\d.]+)", trace)]
    assert len(rates) == len(expected)
    destination = pc.BASE / "board/client"
    destination.mkdir(exist_ok=True)
    shutil.copyfile(out / "bench-K2x2.5-Idle-f15-1920x1080.png", destination / (skin + ".png"))
    return dict(
        board=RUNS[skin],
        skin=skin,
        views=len(frames),
        body="SK_TheGenie_Body_Board",
        pose_clips=len(frames) // 2,
        fixture_sha256=hashlib.sha256(solo(RUNS[skin]).encode()).hexdigest(),
        frame_sha256=hashes,
        fps_range=[min(rates), max(rates)],
    )


def write_report(results, stage):
    cook = json.loads((pc.WORK / "game_cook.json").read_bytes())
    exe = stage / "Unmatched/Binaries/Win64/Unmatched.exe"
    assert cook["exe_sha256"] == hashlib.sha256(exe.read_bytes()).hexdigest()
    assert {r["skin"] for r in results} == set(RUNS)
    report = dict(
        status="PASS",
        configuration="Development",
        exe_sha256=cook["exe_sha256"],
        runtime_sha256=cook["runtime_sha256"],
        renderer="DX12",
        preset="High",
        fps_cap=60,
        views=["K1", "K2x2.5"],
        results=results,
    )
    (pc.WORK / "game_bench.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
    print("PASS", sum(r["views"] for r in results), "packaged frames")


if __name__ == "__main__":
    stage = Path(sys.argv[1]).resolve()
    out = Path(sys.argv[2]).resolve()
    for skin in RUNS:
        if "--check" not in sys.argv:
            run(stage, skin, out / skin)
    result = [check(skin, out / skin) for skin in RUNS]
    write_report(result, stage)
