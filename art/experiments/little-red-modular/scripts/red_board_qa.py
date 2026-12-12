"""Match packaged board screenshots to engine traces, registry and cook output."""

from red_output import write_text, pending_output
from red_automation import existing_sounds
import argparse
import csv
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import shutil

import numpy as np
from PIL import Image

from red_registry import REPO, ROOT, WORK, modular, fighter, REGISTRY

CASES = {
    "classic": (
        "Marmoreal",
        "classic",
        ["K2x5", "K1"],
        {
            "Idle": 15,
            "Walk": 6,
            "LungeAttack": 7,
            "HitReact": 6,
            "DefenseBlock": 9,
            "DeathSettle": 25,
            "Victory": 29,
        },
    ),
    "wolf": ("Sarpedon", "wolf_hunter", ["K2x5"], {"Idle": 15, "DefenseBlock": 9, "HitReact": 7}),
    "village": (
        "Marmoreal",
        "village_hoodless",
        ["K2x5"],
        {"Idle": 15, "LungeAttack": 7, "DeathSettle": 25},
    ),
    "ash": ("Marmoreal", "classic", ["K2x5"], {"Idle": 15}),
    "hover": ("Marmoreal", "classic", ["K2x5"], {"Idle": 15}),
    "reducedarc": ("Marmoreal", "classic", ["K2x5"], {"LungeAttack": 7}),
    "hit": ("Marmoreal", "classic", ["K2x5"], {"HitReact": 6}),
    "travel": ("Marmoreal", "classic", ["K2x5"], {"Walk": 10}),
}
ARCHIVE = {
    ("classic", "K2x5", "Idle"): "classic.png",
    ("classic", "K2x5", "LungeAttack"): "contact.png",
    ("classic", "K1", "Idle"): "board.png",
    ("wolf", "K2x5", "Idle"): "wolf.png",
    ("village", "K2x5", "Idle"): "village.png",
    ("ash", "K2x5", "Idle"): "ash.png",
    ("hover", "K2x5", "Idle"): "hover.png",
    ("reducedarc", "K2x5", "LungeAttack"): "reduced.png",
    ("hit", "K2x5", "HitReact"): "hit.png",
    ("travel", "K2x5", "Walk"): "travel.png",
}
PROJECT = REPO / "unreal/Unmatched"
CONTENT = PROJECT / "Content/Experiments/LittleRedModular"
STAGED = ROOT / "export/board-client/Windows"


def sha(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


def one(pattern, data):
    item = re.search(pattern, data, re.MULTILINE)
    if not item:
        raise ValueError(f"Missing trace {pattern}")
    return item


def check_case(key, path):
    board, skin, views, poses = CASES[key]
    trace, log = path / "bench.trace.log", path / "client.log"
    t = trace.read_text(encoding="utf-8-sig", errors="replace")
    raw = log.read_text(encoding="utf-8-sig", errors="replace")
    one(r"Mounted IoStore container .*Unmatched-Windows.utoc", raw)
    one("-BenchFixture=.*S08Bench" + board + "-Huntsman.json", raw)
    if re.search(r"Fatal error|Assertion failed|Ensure condition failed|Unhandled Exception", raw, re.I):
        raise ValueError(f"Engine failure in {path}")
    issues = [
        line
        for line in raw.splitlines()
        if re.search(r"LittleRedModular|LittleRed_", line, re.I)
        and re.search(r": (?:Warning|Error):|Failed to load|Can't find", line, re.I)
    ]
    if issues:
        raise ValueError(issues[:5])
    exact = one(
        r"ARTPREVIEW heroesV2 fighter=f-1-hero modular=1 skin="
        + skin
        + r" parts=10 props=2 yaw=([-\d.]+) scale=([\d.]+) clips=7/7 budget=84.5",
        t,
    )
    one(r"BENCH done views=" + str(len(views)) + r" poses=" + str(len(poses)) + r" ", t)
    facing = one(r"FACING fighter=f-1-hero .*?off=([-\d.]+) .*?cap=15\b", t)
    lighting = one(r"hero-light rig fighter=f-1-hero .*?key=([\d.]+)lux", t)
    profile = board.lower() + "-night"
    profiles = PROJECT / "Config/ArtBoards/S08ArtBoardProfiles.json"
    base_lux = json.loads(profiles.read_bytes())["lightProfiles"][profile]["heroLight"]["key"]["lux"]
    expected_lux = base_lux * modular()["keyLightScale"]
    if abs(float(facing[1])) > 15 or abs(float(lighting[1]) - expected_lux) > 0.02:
        raise ValueError((facing[0], lighting[0]))
    if abs(84.513 / modular()["figureTopUU"] - float(exact[2])) > 0.00006:
        raise ValueError(exact[0])
    capsule = one(
        r"click capsule fighter=f-1-hero mesh=SK_LittleRed_Body .*?radius=([\d.]+).*?top=84.5 bodyCollision=0",
        t,
    )
    if not 14 <= float(capsule[1]) <= 22:
        raise ValueError(("Click capsule", capsule[0]))
    if key == "ash":
        one(r"dissolve bench fighter=f-1-hero progress=0.50 style=ash mi=modular-cpd", t)
    if key == "hover":
        one("INPUT hover src=flag fighter=f-1-hero", t)
        one("FX bench channels fighter=f-1-hero flash=0.00 rim=0.60 width=0.20", t)
    checks = {"click_capsule_radius_uu": float(capsule[1])}
    if key == "hit":
        one("FX bench channels fighter=f-1-hero flash=1.00 rim=1.00 width=0.35", t)
        checks["flash_and_rim"] = [1.0, 1.0, 0.35]
    if key == "travel":
        pose = one(
            r"MS-ANIM bench-pose hero=f-1-hero path=(\S+) hold=420 step=280 .*?edge=(\d+) hopUU=([\d.]+) leanDeg=([-\d.]+)",
            t,
        )
        if int(pose[2]) != 1 or float(pose[3]) != 0 or float(pose[4]) != 0:
            raise ValueError(("Travel height or rotation", pose[0]))
        checks["travel"] = dict(
            path=pose[1], edge=int(pose[2]), hop_uu=float(pose[3]), lean_deg=float(pose[4])
        )
    if key == "reducedarc":
        one(r"-S08ReducedMotion", raw)
    shots = re.findall(r"SHOT figure fighter=f-1-hero bbox=\(([^)]+)\) .*?art=1 blockout=0 ", t)
    expected = len(poses) * len(views)
    reference = json.loads((REPO / "docs/art-pipeline/render-reference.json").read_bytes())["requires"]
    stamps = [
        dict(re.findall(r"([\w.]+)=([^ ]+)", line)) for line in t.splitlines() if "RENDER tag=SHOT " in line
    ]
    if len(stamps) != expected:
        raise ValueError(("Missing render stamps", len(stamps), expected))
    for stamp in stamps:
        if stamp["profile"] != profile or stamp["profilesSha256"].lower() != sha(profiles):
            raise ValueError(("Wrong board lighting", stamp["profile"], profile))
        diff = {k: (stamp.get(k), v) for k, v in reference.items() if stamp.get(k) != v}
        if stamp.get("reference") != "1" or diff:
            raise ValueError(("Invalid render preset", diff))
    if len(re.findall(r"SHOT figure fighter=[^ ]+ .*?art=1 blockout=0 ", t)) != 6 * expected:
        raise ValueError("Incomplete standard board")
    if len(shots) != expected:
        raise ValueError(("shot count", len(shots), expected))
    for box in shots:
        x, y, X, Y = [int(n) for n in box.split(",")]
        if not 0 <= x < X <= 1920 or not 0 <= y < Y <= 1080:
            raise ValueError((path, box))
    files = {}
    for clip, frame in poses.items():
        one(r"clippose fighter=f-1-hero clip=" + clip + " frame=" + str(frame) + r" .*?rootDeltaUU=0.00", t)
        for view in views:
            shot = path / f"bench-{view}-{clip}-f{frame:02d}-1920x1080.png"
            one("BENCH shot view=" + view + r" saved=1 .*?" + re.escape(shot.name), t)
            with Image.open(shot) as im:
                if im.size != (1920, 1080) or max(b - a for a, b in im.convert("RGB").getextrema()) < 40:
                    raise ValueError(shot)
            files[shot.name] = sha(shot)
            keep = ARCHIVE.get((key, view, clip))
            if keep:
                target = ROOT / "review" / keep
                target.parent.mkdir(exist_ok=True)
                with pending_output(target) as pending:
                    shutil.copyfile(shot, pending)
                if sha(target) != files[shot.name]:
                    raise ValueError(keep)
    if len(set(files.values())) != expected:
        raise ValueError("Duplicated shots in " + key)
    return dict(
        board=board,
        skin=skin,
        views=views,
        poses=poses,
        blockout=0,
        mesh_parts=10,
        props=2,
        clips=7,
        model_scale=float(exact[2]),
        reference_frames=len(stamps),
        lighting_profile=stamps[0]["profile"],
        rest_deviation_deg=float(facing[1]),
        base_lux=base_lux,
        key_lux=float(lighting[1]),
        trace_sha256=sha(trace),
        log_sha256=sha(log),
        images=files,
        **checks,
    )


def visual_effects(classic):
    """Compare matching poses in the live fighter bounds. Shader parameters alone don't prove visibility."""
    results = {}
    for tag, active, idle, limit in (
        ("contact_vs_reduced", "contact", "reduced", 1000),
        ("hover_vs_idle", "hover", "classic", 250),
        ("ash_vs_idle", "ash", "classic", 1000),
        ("hit_vs_reaction", "hit", None, 1000),
    ):
        root = ROOT / "review"
        ref = (root / (idle + ".png")) if idle else classic / "bench-K2x5-HitReact-f06-1920x1080.png"
        first = root / (active + ".png")
        trace = (classic / "bench.trace.log").read_text(encoding="utf-8-sig")
        box = one(r"SHOT figure fighter=f-1-hero bbox=\(([^)]+)\)", trace)[1]
        x, y, xx, yy = [int(n) for n in box.split(",")]
        with Image.open(first) as a, Image.open(ref) as b:
            diff = np.asarray(a.convert("RGB"), dtype=np.int16) - np.asarray(
                b.convert("RGB"), dtype=np.int16
            )
        idle_box = [x, y, xx, yy]
        # The skeletal bounds exclude held props. In a lunge they extend outside
        # the idle capsule. Enclose the full arm span in the fixed camera shot.
        if active == "contact":
            margin = (xx - x) // 2
            x, xx = max(0, x - margin), min(diff.shape[1], xx + margin)
        inside = diff[y:yy, x:xx]
        changes = int((np.max(np.abs(inside), axis=-1) > 45).sum())
        bright = int((inside.mean(axis=-1) > 35).sum())
        if changes < limit or (active != "ash" and bright < limit):
            raise ValueError(("No clear image change at the figure", tag, changes, bright))
        results[tag] = {
            "idle_bounds_px": idle_box,
            "compared_bounds_px": [x, y, xx, yy],
            "max_channel_change_above_45": changes,
            "mean_brightening_above_35": bright,
            "reference_sha256": sha(ref),
            "frame_sha256": sha(first),
        }
    return results


def inventory(path):
    key = "../../../Unmatched/Content/Experiments/LittleRedModular/"
    prior = existing_sounds()
    audio_prefix = "../../../Unmatched/Content/"
    expected = {
        audio_prefix + sound.removeprefix("/Game/") + ".uasset": sound
        for group in prior.values()
        for sound in group
    }
    # A path in the registry or an export header alone cannot prove a playable cooked wave.
    master = json.loads((ROOT / "audio/performance.json").read_bytes())
    wave_paths = set(prior["voice"]) | {x["package"] for x in master["takes"] if x["kind"] == "SFX"}
    if len(wave_paths) != 108:
        raise ValueError("Expected 75 voice recordings and 33 effects")
    # UE 5.9 lists the export as .uasset and the external payload as .ubulk.
    # Require the same PackageId for both so swapped labels cannot fake a pair.
    wave_names = {
        audio_prefix + s.removeprefix("/Game/") + ext: (s, kind)
        for s in wave_paths
        for ext, kind in ((".uasset", "ExportBundleData"), (".ubulk", "BulkData"))
    }
    wave_chunks = {s: {} for s in sorted(wave_paths)}
    entries, packed = [], {}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream, skipinitialspace=True):
            name = row["Filename"]
            if name.startswith(key):
                entries.append(row)
            if name in wave_names:
                package, key_type = wave_names[name]
                item = wave_chunks[package]
                if (
                    row["ChunkType"] != key_type
                    or key_type in item
                    or not re.fullmatch(r"0x[0-9A-Fa-f]{40}", row["Hash"])
                    or int(row["Size"]) <= 0
                    or int(row["CompressedSize"]) <= 0
                    or not re.fullmatch(r"0x[0-9A-Fa-f]{1,16}", row["PackageId"])
                    or int(row["PackageId"], 16) == 0
                    or not re.fullmatch(r"[0-9A-Fa-f]{24}", row["ChunkId"])
                    or int.from_bytes(bytes.fromhex(row["ChunkId"][:16]), "little")
                    != int(row["PackageId"], 16)
                ):
                    raise ValueError(("Invalid audio chunk", name, key_type))
                item[key_type] = {
                    "sha": row["Hash"],
                    "bytes": int(row["CompressedSize"]),
                    "package_id": row["PackageId"],
                }
            if name in expected and row["ChunkType"] == "ExportBundleData":
                if expected[name] in packed or int(row["Size"]) <= 0 or not row["Hash"]:
                    raise ValueError(("Invalid existing sound", name))
                packed[expected[name]] = row["Hash"]
    if any(set(x) != {"ExportBundleData", "BulkData"} for x in wave_chunks.values()):
        raise ValueError(
            ("Missing audio export or stream", [s for s, v in wave_chunks.items() if len(v) != 2])
        )
    if any(
        x["BulkData"]["package_id"] != x["ExportBundleData"]["package_id"] for x in wave_chunks.values()
    ) or len({x["BulkData"]["package_id"] for x in wave_chunks.values()}) != len(wave_paths):
        raise ValueError("Unpaired audio package ids")
    if len({x["BulkData"]["sha"] for x in wave_chunks.values()}) != len(wave_paths):
        raise ValueError("Duplicate cooked voice or Foley audio")
    if set(packed) != set(expected.values()):
        raise ValueError(("Unpackaged audio", sorted(set(expected.values()) - set(packed))))
    assets = [r["Filename"][len(key) :] for r in entries if r["ChunkType"] == "ExportBundleData"]
    required = {p.relative_to(CONTENT).as_posix() for p in CONTENT.rglob("*.uasset")}
    if (
        len(assets) != 227
        or set(assets) != required
        or any(int(r["Size"]) <= 0 or not r["Hash"] for r in entries)
    ):
        raise ValueError(
            ("Cooked payload mismatch", sorted(required - set(assets)), sorted(set(assets) - required))
        )
    return dict(
        source="UnrealPak IoStore -List",
        containers="Unmatched-Windows.utoc",
        listing_sha256=sha(path),
        exports=len(assets),
        soundwaves=wave_chunks,
        outside_hero_folder={k: {s: packed[s] for s in group} for k, group in prior.items()},
        by_directory=dict(sorted(Counter(a.split("/")[0] for a in assets).items())),
        chunks=dict(sorted(Counter(r["ChunkType"] for r in entries).items())),
        compressed_bytes=sum(int(r["CompressedSize"]) for r in entries),
        export_table_sha256=hashlib.sha256(json.dumps(sorted(assets)).encode()).hexdigest(),
    )


def compare_captures(args, board):
    """Keep the pre-audio measurements tied to their own build and hashes."""
    baseline = json.loads((WORK / "pre_performance.json").read_bytes())
    frames = {}
    for key, case in board["cases"].items():
        for name, after in case["images"].items():
            tag = f"{key}/{name}"
            before = baseline["frames"][tag]
            item = {"before": before, "after": after}
            if args.prior_root is not None:
                label = "ReducedArc" if key == "reducedarc" else key.title()
                previous = args.prior_root / (label + "Vo") / name
                if sha(previous) != before:
                    raise ValueError("Changed baseline frame: " + tag)
                with Image.open(previous) as a, Image.open(getattr(args, key) / name) as b:
                    if a.size != b.size or a.size != (1920, 1080):
                        raise ValueError("Wrong comparison size")
                    diff = np.abs(
                        np.array(a.convert("RGB"), dtype=np.int16)
                        - np.array(b.convert("RGB"), dtype=np.int16)
                    )
                item["mean_absolute_rgb"] = round(float(diff.mean()), 5)
                item["pixels_above_45"] = int(np.count_nonzero(diff.max(axis=2) > 45))
            frames[tag] = item
    if set(frames) != set(baseline["frames"]):
        raise ValueError("Incomplete comparison with 41d62573c")
    return dict(
        build=board["build"],
        previous=baseline["build"],
        compared_pixels=args.prior_root is not None,
        method="Same 25 board views. Preserve both SHA-256 lists. Optional comparison of full RGB frames at 1920x1080, threshold >45 in any channel.",
        frames=frames,
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("uat", type=Path)
    ap.add_argument(
        "--prior-root",
        type=Path,
        help="Optional directory with the original ClassicVo, WolfVo and other 41d62573c runs",
    )
    for k in CASES:
        ap.add_argument(k, type=Path)
    args = ap.parse_args()
    if fighter(json.loads(REGISTRY.read_bytes()))["modular"] != modular():
        raise ValueError("Stale configuration")
    build = STAGED / "BuildStamp.json"
    stamp = json.loads(build.read_bytes())
    if stamp["config"] != "Development":
        raise ValueError(stamp)
    uat = args.uat.read_text(encoding="utf-8-sig", errors="replace")
    one("BUILD SUCCESSFUL", uat)
    one(r"AutomationTool exiting with ExitCode=0", uat)
    fingerprint = dict(
        stamp_sha256=sha(build),
        container_sha256=sha(STAGED / "Unmatched/Content/Paks/Unmatched-Windows.utoc"),
        exe_sha256=sha(STAGED / "Unmatched/Binaries/Win64/Unmatched.exe"),
    )
    for name in CASES:
        if json.loads((getattr(args, name) / "staged.json").read_bytes()) != fingerprint:
            raise ValueError("Capture belongs to another build: " + name)
    cases = {name: check_case(name, getattr(args, name)) for name in CASES}
    files = {
        f.relative_to(CONTENT).as_posix(): sha(f)
        for f in CONTENT.rglob("*")
        if f.suffix in (".uasset", ".umap")
    }
    if len(files) != 228:
        raise ValueError(len(files))
    checked = {file.name: sha(file) for file in sorted((ROOT / "review").glob("*.png"))}
    if set(checked) != set(ARCHIVE.values()) or checked["contact.png"] == checked["reduced.png"]:
        raise ValueError("Missing or duplicate review captures")
    proof = dict(
        status="PASS",
        platform="Windows Development",
        cooked=inventory(args.classic / "container.csv"),
        map="/Game/S08/S08Arena",
        mode="packaged -Bench, local fixtures, no network service",
        build_source_hash=stamp["sourceHash"],
        build=fingerprint,
        uat_log_sha256=sha(args.uat),
        source_packages_sha256=hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest(),
        package_counts=dict(Counter(p.split("/")[0] for p in files)),
        captured=sum(len(v["images"]) for v in cases.values()),
        evidence=checked,
        comparisons=visual_effects(args.classic),
        cases=cases,
    )
    pair = compare_captures(args, proof)
    write_text(
        WORK / "performance_frames.json", json.dumps(pair, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    write_text((WORK / "board_qa.json"), json.dumps(proof, indent=2) + "\n", encoding="utf-8", newline="\n")
    print("Reviewed", proof["captured"], "packaged captures")


if __name__ == "__main__":
    main()
