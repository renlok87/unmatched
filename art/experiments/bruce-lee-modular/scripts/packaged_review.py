"""Verify both cameras and all 84 screenshots in a single Windows Development package."""

from pathlib import Path
import argparse
import json
import re

from PIL import Image, ImageStat
from bench_runtime import check_run
from ensemble import CLIPS, SKINS, SPEC
from game_sheets import label, frame, GOLD, PAPER, MUTED
from match_manifest import WORK, get, require, sha
from verify_match import REPO, PACK, read


MAPS = ("Marmoreal", "Sarpedon")
VIEWS = ("K2x5", "K1")
SELECTED = (("Idle", "DefenseBlock", "LungeAttack"), ("LungeAttack", "Victory", "Idle"))
REFERENCE = REPO / "docs/art-pipeline/render-reference.json"


def run_path(folder, arena, skin):
    return folder / f"{arena}-{skin}"


def inspection(path, skin, arena, build):
    require(read(path / "build.json") == build, "Different packaged binary")
    logs = (path / "client.log").read_text(encoding="utf-8-sig", errors="replace")
    require("Mounted IoStore container" in logs and "Unmatched-Windows.utoc" in logs, "IoStore not mounted")
    require("-S08ModularNextLevel" in logs and "Build Configuration: Development" in logs, "Runtime")
    errors = [
        s
        for s in logs.splitlines()
        if "brucelee" in s.lower() and re.search(r"Warning:|Error:|Load Failed|Failed to", s)
    ]
    require(not errors, errors[:4])
    trace = (path / "bench.trace.log").read_text(encoding="utf-8-sig")
    who = "f-1-hero"
    require(
        "BENCH done views=2 poses=7" in trace
        and f"BENCH scene fixture=S08Bench{arena}-BruceLee.json " in trace
        and f"hero={who} art=1 profile={arena.lower()}-original " in trace,
        "Wrong board run",
    )
    capsule = re.search(
        rf"ARTPREVIEW click capsule fighter={who} mesh=SK_BruceLee_Board_Body "
        r"physicsAsset=0 radius=([\d.]+) halfHeight=44.0 top=88.0 bodyCollision=0 source=meshBounds",
        trace,
    )
    require(capsule and 14 <= float(capsule[1]) <= 22, "Wrong click geometry")
    require("ARTPREVIEW clippose error" not in trace and "saved=0" not in trace, "Bench failure")
    require(len(list(path.glob("bench-*.png"))) == 14 and trace.count("BENCH shot view=") == 14, "Shot count")
    rows = [dict(re.findall(r"([\w.]+)=(\S+)", s)) for s in trace.splitlines() if "RENDER tag=BENCH " in s]
    expected = {**read(REFERENCE)["requires"], "preset": "High", "reference": "1"}
    require(len(rows) == 14, "No render evidence")
    for row in rows:
        diff = {k: (v, row.get(k)) for k, v in expected.items() if row.get(k) != v}
        require(not diff, ("Non-reference renderer", diff))
    require(len({r["profilesSha256"] for r in rows}) == 1, "Board profile changed")
    actor = {}
    for view in VIEWS:
        exact = re.findall(rf"BENCH view={view} shot-camera dist=([.\d]+) target=([.\d]+) exact=1", trace)
        require(len(exact) == 7 and all(abs(float(a) - float(b)) <= 0.1 for a, b in exact), view + " camera")
        require(trace.count(f"BENCH shot view={view} saved=1") == 7, view + " missing screenshots")
        info = check_run(path, skin, who, get("board_unreal.json")["scale"], view)
        for pose in info["poses"].values():
            x, y, w, h = pose["actor_rect_px"]
            with Image.open(path / pose["screenshot"]) as photo:
                pixels = photo.crop((x, y, x + w, y + h)).convert("RGB")
                require(max(ImageStat.Stat(pixels).stddev) > 12, "Blank actor rectangle")
        actor[view] = info["poses"]
    return dict(
        skin=skin,
        scale=info["scale"],
        actor=who,
        capsule_radius_uu=float(capsule[1]),
        parts=info["parts"],
        props=info["props"],
        trace_sha256=info["trace_sha256"],
        profile=rows[0]["profile"],
        profile_sha256=rows[0]["profilesSha256"],
        reference_frames=len(rows),
        views=actor,
    )


def tile(path, row, dims, scale=1):
    w, h = dims
    _, _, rw, rh = row["actor_rect_px"]
    factor = max(scale, (rw + 8) / w, (rh + 8) / h)
    size = (round(w * factor), round(h * factor))
    with Image.open(path / row["screenshot"]) as pic:
        crop = frame(pic.convert("RGB"), row["actor_rect_px"], size)
        return crop.resize(dims, Image.Resampling.LANCZOS)


def sheets(folder, tests):
    panel = Image.new("RGB", (1770, 1870), PAPER)
    label(panel, 38, 24, "Брюс Ли   /   В игре", 42, True)
    label(panel, 1730, 37, "WINDOWS    ·    UE 5.9    ·    HIGH    ·    1920 × 1080", 21, True, GOLD, "rt")
    for n, arena in enumerate(MAPS):
        y = 104 + n * 877
        label(panel, 39, y, arena, 32, True, GOLD)
        for i, skin in enumerate(SKINS):
            x = 38 + i * 569
            path = run_path(folder, arena, skin)
            rows = tests[arena][skin]["views"]
            key = SELECTED[n][i]
            scene = rows["K2x5"][key]
            panel.paste(tile(path, scene, (556, 658), 1.28), (x, y + 52))
            panel.paste(tile(path, rows["K1"][key], (175, 126)), (x, y + 722))
            label(panel, x + 191, y + 749, SPEC["skins"][skin]["label"], 23, True)
            label(panel, x + 191, y + 793, f"{key}    /    {scene['frame']:02}", 21, fill=MUTED)
        for view in VIEWS:
            dims = (294, 359) if view == "K2x5" else (203, 166)
            w, h = dims
            sheet = Image.new("RGB", (7 * (w + 5), 3 * (h + 5)), PAPER)
            for i, skin in enumerate(SKINS):
                for j, key in enumerate(CLIPS):
                    shot = tests[arena][skin]["views"][view][key]
                    crop = tile(run_path(folder, arena, skin), shot, dims, 2.36 if view == "K2x5" else 1)
                    sheet.paste(crop, (j * (w + 5), i * (h + 5)))
            sheet.save(folder / f"qa-{arena}-{view}.png")
    return panel


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path, help="Contains <Map>-<skin> folders made by review_match.ps1")
    p.add_argument("--release", action="store_true")
    args = p.parse_args()
    build = read(run_path(args.root, MAPS[0], SKINS[0]) / "build.json")
    tests = {}
    hashes = set()
    for arena in MAPS:
        tests[arena] = {}
        for skin in SKINS:
            path = run_path(args.root, arena, skin)
            record = inspection(path, skin, arena, build)
            tests[arena][skin] = record
            hashes.update(pose["sha256"] for view in record["views"].values() for pose in view.values())
            print(arena, skin, "14 frames", record["profile"])
    require(len(hashes) == 84, "Duplicate images")
    file = PACK if args.release else args.root
    panel = sheets(args.root, tests)
    panel.save(file / "fields.png")
    result = dict(
        status="PASS",
        hero="BruceLee",
        build=build,
        board_sha256=sha(WORK / "board_unreal.json"),
        render_reference=read(REFERENCE)["requires"],
        frames=len(hashes),
        sheet=sha(file / "fields.png"),
        maps=tests,
    )
    (file / "windows.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf8", newline="\n")
    print("Windows captures PASS", len(hashes))


if __name__ == "__main__":
    main()
