"""Audit a packaged UE 5.9 Windows build, including the streamed bytes of every Huntsman sound."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path
import re
import subprocess


BASE = Path(__file__).resolve().parents[1]
GAME = BASE.parents[2] / "unreal/Unmatched"
MODEL = "Experiments/HuntsmanModular/"
BOARD = MODEL + "Board/"
STUDIO = MODEL + "Meshes/"
REGISTRY = Path("Config/Heroes/S08HeroesV2.json")
MOUNT = "../../../Unmatched/Content/"


def read(path):
    return json.loads(path.read_text("utf-8-sig"))


def board_surfaces(game):
    boards = {item["id"]: item for item in read(game / "Config/ArtBoards/S08ArtBoardProfiles.json")["boards"]}
    paths = {"/Game/EnvMaps/M_MapBoard"}
    for board in ("marmoreal-original", "sarpedon-original"):
        image = boards[board]["mapImage"]
        paths.update(image[k] for k in ("materialInstance", "bc", "mask"))
    return {p.removeprefix("/Game/") + ".uasset" for p in paths}


def required_files(game):
    content = game / "Content"
    expected = {
        path.removeprefix("/Game/") + ".uasset"
        for path in read(BASE / "contract/board_manifest.json")["meshes"].values()
    }
    actual = {p.relative_to(content).as_posix() for p in (content / BOARD).rglob("*.uasset")}
    if len(expected) != 15 or actual != expected:
        raise ValueError("Game mesh inventory does not match the board manifest")
    # Keep the common skeleton and physics asset, omit all 15 dense showcase meshes.
    models = {
        p.relative_to(content).as_posix()
        for p in (content / MODEL).rglob("*.uasset")
        if not p.is_relative_to(content / STUDIO)
    }
    models.update({STUDIO + f"SK_Huntsman_Body_{kind}.uasset" for kind in ("Skeleton", "PhysicsAsset")})
    audio = {
        v["package"].removeprefix("/Game/") + ".uasset"
        for group in read(BASE / "work/soundwaves.json")["banks"]
        for v in group["variants"]
    }
    boards = board_surfaces(game)
    if (len(models), len(audio), len(boards)) != (192, 10, 7):
        raise ValueError("Incomplete source package list")
    return {
        "model": models,
        "audio": audio,
        "audio_bulk": {p.removesuffix(".uasset") + ".ubulk" for p in audio},
        "boards": boards,
        "board_bulk": {p.removesuffix(".uasset") + ".ubulk" for p in boards if Path(p).name.startswith("T_")},
        "model_bulk": {p.removesuffix(".uasset") + ".ubulk" for p in models if Path(p).name.startswith("SM_")},
    }


def inspect_container(rows, required):
    wanted = set().union(*required.values())
    found = {}
    for row in rows:
        path = row["Filename"].removeprefix(MOUNT)
        if path.startswith(MODEL) and path.endswith(".umap"):
            raise ValueError(f"Authoring level shipped in game: {path}")
        if path.startswith(STUDIO) and path.endswith((".uasset", ".ubulk")) and path not in wanted:
            raise ValueError(f"Studio geometry shipped in game: {path}")
        if path.startswith(BOARD) and path.endswith((".uasset", ".ubulk")) and path not in wanted:
            raise ValueError(f"Unexpected board geometry: {path}")
        if path not in wanted:
            continue
        kind = "BulkData" if path.endswith(".ubulk") else "ExportBundleData"
        if path in found or row["ChunkType"] != kind or min(int(row[k]) for k in ("Size", "CompressedSize")) <= 0:
            raise ValueError(f"Duplicate or invalid {kind}: {path}")
        if not re.fullmatch("0x[0-9a-fA-F]{40}", row["Hash"]) or not int(row["Hash"], 16):
            raise ValueError(f"Invalid chunk hash: {path}")
        found[path] = row
    missing = wanted.difference(found)
    if missing:
        raise ValueError(f"Missing {len(missing)} cooked files, first: {min(missing)}")
    report = {}
    for group, paths in required.items():
        hashes = {p: found[p]["Hash"] for p in sorted(paths)}
        if group == "audio_bulk" and len(set(hashes.values())) != len(hashes):
            raise ValueError("Duplicate audio payloads")
        report[group] = {
            "files": len(hashes),
            "compressed_bytes": sum(int(found[p]["CompressedSize"]) for p in paths),
            "sha256": hashlib.sha256(json.dumps(hashes, separators=(",", ":")).encode()).hexdigest(),
        }
    return report


def verify(game, stage, out, unrealpak):
    paks = stage / "Unmatched/Content/Paks"
    container = paks / "Unmatched-Windows.utoc"
    archive = paks / "Unmatched-Windows.pak"
    registry = game / REGISTRY
    for path in (container, archive, registry, unrealpak):
        if not path.is_file():
            raise FileNotFoundError(path)
    required = required_files(game)
    out.mkdir(parents=True, exist_ok=False)
    listing = out / "container.csv"
    with (out / "unrealpak.log").open("wb") as log:
        subprocess.run(
            [unrealpak, f"-ListContainer={container}", f"-Csv={listing}"],
            stdout=log,
            stderr=subprocess.STDOUT,
            check=True,
        )
        subprocess.run(
            [unrealpak, archive, "-Extract", out, "-Filter=*/S08HeroesV2.json"],
            stdout=log,
            stderr=subprocess.STDOUT,
            check=True,
        )
    packed = (out / "Unmatched" / REGISTRY).read_bytes()
    if packed != registry.read_bytes():
        raise ValueError("Staged fighter registry differs from this checkout")
    with listing.open(encoding="utf-8-sig", newline="") as stream:
        report = inspect_container(csv.DictReader(stream, skipinitialspace=True), required)
    report["registry_sha256"] = hashlib.sha256(packed).hexdigest()
    (out / "cook.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("out", type=Path, help="New directory for the listing, registry and report")
    args.add_argument("--stage", type=Path, default=GAME / "Saved/StagedBuilds/Windows")
    args.add_argument(
        "--unrealpak",
        type=Path,
        default=Path("C:/Program Files/Epic Games/UE_5.9/Engine/Binaries/Win64/UnrealPak.exe"),
    )
    options = args.parse_args()
    print(json.dumps(verify(GAME, options.stage.resolve(), options.out.resolve(), options.unrealpak), indent=2))
