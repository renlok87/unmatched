# /// script
# requires-python = ">=3.11"
# dependencies = ["blake3==1.0.8"]
# ///
"""Audit a packaged UE 5.9 Windows build, including the streamed bytes of every Huntsman sound."""

from __future__ import annotations

import argparse
import csv
import hashlib
import importlib
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

import voice_check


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


def required_files(game, *, with_voice=True):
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
    speech = voice_check.inventory(game) if with_voice else set()
    if (len(models), len(audio), len(boards)) != (192, 10, 7):
        raise ValueError("Incomplete source package list")
    return {
        "model": models,
        "audio": audio,
        **(
            {"voice": speech, "voice_bulk": {p.removesuffix(".uasset") + ".ubulk" for p in speech}}
            if with_voice
            else {}
        ),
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
        if path.startswith(voice_check.VOICE) and path.endswith((".uasset", ".ubulk")) and path not in wanted:
            raise ValueError(f"Unexpected Huntsman voice package: {path}")
        if path.startswith(MODEL) and path.endswith(".umap"):
            raise ValueError(f"Authoring level shipped in game: {path}")
        if path.startswith(STUDIO) and path.endswith((".uasset", ".ubulk")) and path not in wanted:
            raise ValueError(f"Studio geometry shipped in game: {path}")
        if path.startswith(BOARD) and path.endswith((".uasset", ".ubulk")) and path not in wanted:
            raise ValueError(f"Unexpected board geometry: {path}")
        if path not in wanted:
            continue
        kind = "BulkData" if path.endswith(".ubulk") else "ExportBundleData"
        if path in found or row["ChunkType"] != kind or not 0 < int(row["CompressedSize"]) <= int(row["Size"]):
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
        if group in CHARACTER_GROUPS and len({v.lower() for v in hashes.values()}) != len(hashes):
            if group == "audio_bulk":
                raise ValueError("Duplicate audio payloads")
            raise ValueError(f"Duplicate {group} payloads")
        report[group] = {
            "files": len(hashes),
            "compressed_bytes": sum(int(found[p]["CompressedSize"]) for p in paths),
            "sha256": hashlib.sha256(json.dumps(hashes, separators=(",", ":")).encode()).hexdigest(),
        }
    return report


CHARACTER_GROUPS = ("model", "model_bulk", "audio", "audio_bulk", "voice", "voice_bulk")


def release_hashes():
    # Preserve the historical geometry proof. These banks were recorded later.
    original = read(BASE / "gameplay/board/verification.json")["cook"]
    voices = read(voice_check.DELIVERY / "client.json")["cook"]
    return {**original, "voice": voices["voice"], "voice_bulk": voices["voice_bulk"]}


def check_release_hashes(result, expected):
    # Compare decompressed UE chunk hashes. Container offsets, unrelated fighters,
    # registry line endings and compression ratios can vary between cooks.
    for group in CHARACTER_GROUPS:
        if result[group]["sha256"] != expected[group]["sha256"]:
            raise ValueError(f"Cooked {group} differs from the approved Huntsman delivery")


def check_payloads(root, rows, required):
    """Read the bytes UE actually extracted. The IoStore CSV alone only describes the TOC."""
    try:
        from blake3 import blake3
    except ImportError as exc:
        raise RuntimeError("Install blake3 or invoke the checker via uv run --script check_cook.py ...") from exc

    wanted = set().union(*(required[k] for k in CHARACTER_GROUPS))
    for row in rows:
        path = row["Filename"].removeprefix(MOUNT)
        if path not in wanted:
            continue
        item = root / path
        # UE 5.9 UnrealPak splits each ExportBundleData chunk at its header boundary.
        chunks = (item,) if path.endswith(".ubulk") else (item.with_suffix(".uheader"), item.with_suffix(".uexp"))
        if any(not p.is_file() or p.stat().st_size == 0 for p in chunks) or sum(
            p.stat().st_size for p in chunks
        ) != int(row["Size"]):
            raise ValueError(f"Missing or truncated payload: {path}")
        digest = blake3()
        for part in chunks:
            with part.open("rb") as stream:
                while data := stream.read(1024 * 1024):
                    digest.update(data)
        # FIoHash stores the leading 160 bits of BLAKE3.
        if "0x" + digest.hexdigest(length=20) != row["Hash"].lower():
            raise ValueError(f"IoStore payload hash mismatch: {path}")
        wanted.remove(path)
    if wanted:
        raise ValueError(f"Unverified payload: {min(wanted)}")


def verify(game, stage, out, unrealpak, *, candidate=False):
    paks = stage / "Unmatched/Content/Paks"
    container = paks / "Unmatched-Windows.utoc"
    archive = paks / "Unmatched-Windows.pak"
    registry = game / REGISTRY
    for path in (container, container.with_suffix(".ucas"), archive, registry, unrealpak):
        if not path.is_file():
            raise FileNotFoundError(path)
    sync = importlib.import_module("06_sync_s08_heroes_v2")
    sync.verify_board()
    voice_check.verify()
    text = registry.read_bytes().decode("utf-8-sig")
    if sync.registered(text, sync.read_json("contract/ue_manifest.json")) != text:
        raise ValueError("Source registry is not using the verified game wardrobe")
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
        rows = list(csv.DictReader(stream, skipinitialspace=True))
    report = inspect_container(rows, required)
    if not candidate:
        check_release_hashes(report, release_hashes())
    with TemporaryDirectory(dir=out) as tmp, (out / "unrealpak.log").open("ab") as log:
        subprocess.run(
            [unrealpak, container, "-Extract", tmp, "-Filter=*Huntsman*"],
            stdout=log,
            stderr=subprocess.STDOUT,
            check=True,
        )
        check_payloads(Path(tmp) / "Unmatched/Content", rows, required)
    report["verified_payloads"] = sum(len(required[k]) for k in CHARACTER_GROUPS)
    report["release_checked"] = not candidate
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
    args.add_argument(
        "--candidate",
        action="store_true",
        help="Inspect a new cook against its own payloads without asserting equivalence to the published release",
    )
    options = args.parse_args()
    print(
        json.dumps(
            verify(
                GAME, options.stage.resolve(), options.out.resolve(), options.unrealpak, candidate=options.candidate
            ),
            indent=2,
        )
    )
