# /// script
# requires-python = ">=3.11"
# dependencies = ["blake3==1.0.8"]
# ///
"""Read back UE 5.9 IoStore data for the modular Bruce Lee asset and his two audio libraries."""

import argparse
import csv
from pathlib import Path
import json
import subprocess
import tempfile
import wave
import hashlib

from match_manifest import CONTENT, HERO, require, sha, packed, published_board, get
from verify_match import PACK, retained_audio, read


STAGE_ROOT = Path("Unmatched/Content/Paks/Unmatched-Windows")
MOUNT = "../../../Unmatched/Content/"
MODEL = HERO.relative_to(CONTENT).as_posix() + "/"
REG = Path("Config/Heroes/S08HeroesV2.json")


def from_game(s):
    require(s.startswith("/Game/"), s)
    return s[6:] + ".uasset"


def groups():
    voice, stings = retained_audio()
    bins = {"lines": {from_game(p) for p in voice}, "stings": {from_game(p) for p in stings}}
    for p in HERO.rglob("*.uasset"):
        path = p.relative_to(CONTENT).as_posix()
        folder = p.relative_to(HERO).parts[0]
        if folder == "Meshes":
            # Only the skeleton is shared. The board meshes have no physics
            # asset. S08FighterActor sizes a click capsule from the body bounds.
            if p.stem != "SK_BruceLee_Body_Skeleton":
                continue
            folder = "rig"
        bins.setdefault(folder.lower(), set()).add(path)
    require(
        {k: len(v) for k, v in bins.items()}
        == dict(board=10, materials=44, animations=7, textures=64, audio=27, rig=1, lines=42, stings=3),
        "Package groups",
    )
    return bins


def opened_chunks(folder, items, listing):
    from blake3 import blake3

    group = {p: k for k, paths in items.items() for p in paths}
    seen = {}
    for row in listing:
        name = row["Filename"].removeprefix(MOUNT)
        if name.startswith(MODEL) and name.endswith(".umap"):
            raise ValueError("Showcase map included in the game")
        if not name.endswith((".uasset", ".ubulk")):
            continue
        file = Path(name)
        base = file.with_suffix(".uasset").as_posix()
        if base not in group:
            require(not name.startswith((MODEL, "Audio/VO/BruceLee/")), f"Unplanned package {name}")
            continue
        bulk = file.suffix == ".ubulk"
        category = group[base] + ("_bulk" if bulk else "")
        require(row["ChunkType"] == ("BulkData" if bulk else "ExportBundleData"), name)
        size = int(row["Size"])
        compressed = int(row["CompressedSize"])
        require(name not in seen and 0 < compressed <= size, name)
        digest = blake3()
        parts = [file] if bulk else [file.with_suffix(".uheader"), file.with_suffix(".uexp")]
        length = 0
        for part in parts:
            with (folder / part).open("rb") as stream:
                while chunk := stream.read(1024 * 1024):
                    digest.update(chunk)
                    length += len(chunk)
        actual = digest.hexdigest(length=20)
        require(length == size and "0x" + actual == row["Hash"].lower(), f"Bad IoStore payload {name}")
        seen[name] = (category, actual, compressed, size)
    expected = set(group)
    for key in ("lines", "stings"):
        expected.update(Path(p).with_suffix(".ubulk").as_posix() for p in items[key])
    missing = sorted(expected - set(seen))
    require(not missing, f"Missing {len(missing)} cooked items, e.g. {missing[:4]}")
    for key in ("lines", "stings"):
        require(
            len({r[1] for r in seen.values() if r[0] == key + "_bulk"}) == len(items[key]),
            key + " duplicate audio",
        )
    report = {}
    for key in sorted({v[0] for v in seen.values()}):
        included = {p: v for p, v in seen.items() if v[0] == key}
        report[key] = dict(
            count=len(included),
            compressed_bytes=sum(t[2] for t in included.values()),
            bytes=sum(t[3] for t in included.values()),
            digest=packed({k: v[1] for k, v in included.items()}),
        )
    # The transient bank is PCM ForceInline. Unlike VO, its entire sample
    # sequence has to be present verbatim in the export, with no stream chunk.
    require("audio_bulk" not in report, "Streamed combat transient")
    master = get("foley.json")
    clips = {w["name"]: w for bank in master["banks"].values() for w in bank["waves"]}
    verified = {}
    with wave.open(str(PACK / master["preview"]["file"]), "rb") as wav:
        for data in master["preview"]["sequence"]:
            name = data["name"]
            clip = clips[name]
            wav.setpos(data["start_sample"])
            data_bytes = wav.readframes(clip["samples"])
            exported = folder / (clip["asset"][6:] + ".uexp")
            digest = hashlib.sha256(data_bytes).hexdigest()
            require(
                digest == clip["pcm_sha256"] and exported.read_bytes().count(data_bytes) == 1,
                name + " inline PCM",
            )
            verified[name] = digest
    require(len(verified) == len(set(verified.values())) == 27, "Inline sound inventory")
    report["audio"]["inline_pcm_sha256"] = packed(verified)
    print("Verified", len(seen), "IoStore chunks and 27 exact PCM sequences from the extracted bytes")
    return report


def run(stage, out, pak):
    base = stage / STAGE_ROOT
    toc = base.with_suffix(".utoc")
    archive = base.with_suffix(".pak")
    stamp = read(stage / "BuildStamp.json")
    require(
        stamp["config"] == "Development" and toc.with_suffix(".ucas").is_file(), "Missing Development package"
    )
    key = dict(
        source=stamp["sourceHash"],
        executable=sha(stage / "Unmatched/Binaries/Win64/Unmatched.exe").upper(),
        container=sha(toc).upper(),
    )
    items = groups()
    out.mkdir(exist_ok=False, parents=True)
    listing = out / "container.csv"
    with (out / "unrealpak.log").open("wb") as log:

        def invoke(*args):
            subprocess.run(
                [pak, *args],
                stdout=log,
                stderr=subprocess.STDOUT,
                check=True,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )

        invoke(f"-ListContainer={toc}", f"-Csv={listing}")
        invoke(archive, "-Extract", out, "-Filter=*/S08HeroesV2.json")
        game = out / "Unmatched" / REG
        require(
            (CONTENT.parent / REG).read_bytes() == game.read_bytes(),
            "Packaged registry differs from this checkout",
        )
        (actor,) = [r for r in read(game)["fighters"] if r["key"] == "BruceLee"]
        require(
            actor["modular"] == published_board() and actor["audioKey"] == "BRUCELEE", "Wrong runtime fighter"
        )
        with tempfile.TemporaryDirectory(prefix="bl09-", dir=out, ignore_cleanup_errors=False) as folder:
            invoke(toc, "-Extract", folder, "-Filter=*BruceLee*")
            with listing.open(encoding="utf-8-sig", newline="") as stream:
                results = opened_chunks(
                    Path(folder) / "Unmatched/Content", items, csv.DictReader(stream, skipinitialspace=True)
                )
    return dict(
        hero="BruceLee",
        status="PASS",
        build=key,
        registry_sha256=sha(game),
        modular_sha256=packed(actor["modular"]),
        authoring_meshes=0,
        authoring_maps=0,
        groups=results,
    )


def regression(folder, build):
    path = folder / "report/index.json"
    test = read(path)
    require(test["devices"][0]["platform"] == "WindowsEditor", "Editor report required")
    for item in test["tests"]:
        require(
            item["state"] == "Success" and not item["errors"] and not item["warnings"], item["fullTestPath"]
        )
    passed = sorted(s["fullTestPath"] for s in test["tests"])
    require(
        test["succeeded"] == len(passed) >= 52
        and not test["succeededWithWarnings"]
        and not test["notRun"]
        and not test["failed"],
        "Incomplete test run",
    )
    require(
        {"Unmatched.S08.Audio.BruceLee.Bank", "Unmatched.S08.Audio.BruceLee.Cards"} <= set(passed),
        "No Bruce Lee tests",
    )
    return dict(
        hero="BruceLee",
        status="PASS",
        target="UnmatchedEditor Development",
        build=build,
        report_sha256=sha(path),
        successes=passed,
        failed=test["failed"],
        skipped=test["notRun"],
        warnings=test["succeededWithWarnings"],
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument(
        "--editor-report", type=Path, required=True, help="Output of review_match.ps1 -Suite Regression"
    )
    p.add_argument(
        "--pak",
        type=Path,
        default=Path("C:/Program Files/Epic Games/UE_5.9/Engine/Binaries/Win64/UnrealPak.exe"),
    )
    p.add_argument("--release", action="store_true", help="Write the result to gameplay/package.json")
    args = p.parse_args()
    receipt = run(args.stage.resolve(), args.out.resolve(), args.pak)
    checks = regression(args.editor_report, receipt["build"])
    for name, proof in (("package", receipt), ("regression", checks)):
        dst = (PACK if args.release else args.out) / (name + ".json")
        dst.write_text(json.dumps(proof, indent=2) + "\n", encoding="utf8", newline="\n")
        print(dst)
