# /// script
# requires-python = ">=3.11"
# dependencies = ["blake3==1.0.8"]
# ///
"""Check The Genie's active game packages, VO and roster inside a staged UE client."""
import csv
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from blake3 import blake3

import board_check as checks
import thegenie_contract as pc

PAK = Path("C:/Program Files/Epic Games/UE_5.9/Engine/Binaries/Win64/UnrealPak.exe")
MODEL = pc.UE.removeprefix("/Game/") + "/"
VO = "Audio/VO/TheGenie/"


def audit(stage, out):
    mod = checks.gate()
    root = stage / "Unmatched/Content/Paks"
    toc = root / "Unmatched-Windows.utoc"

    def run(*args):
        with (out / "unrealpak.log").open("ab") as log:
            subprocess.run(
                [PAK, *args],
                stdout=log,
                stderr=subprocess.STDOUT,
                check=True,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )

    listing = out / "list.csv"
    run(f"-ListContainer={toc}", f"-Csv={listing}")
    run(toc.with_suffix(".pak"), "-Extract", out, "-Filter=*/S08HeroesV2.json")
    registry = json.loads((out / "Unmatched/Config/Heroes/S08HeroesV2.json").read_bytes())
    (row,) = [x for x in registry["fighters"] if x["key"] == "TheGenie"]
    assert row["modular"] == mod and row["audioKey"] == "THEGENIE"
    audio = {
        VO + "SW_VO_" + key.replace("-", "_") + ".uasset" for key in checks.report("voice_readback")["clips"]
    }
    model = {MODEL + p for p in pc.board_packages()}
    needed = (
        model | audio | {p.replace(".uasset", ".ubulk") for p in audio | model if p in audio or "/SM_" in p}
    )
    files = {}
    with listing.open(encoding="utf-8-sig", newline="") as src:
        for line in csv.DictReader(src, skipinitialspace=True):
            path = line["Filename"].removeprefix("../../../Unmatched/Content/")
            if not path.startswith((MODEL, VO)):
                continue
            if path.endswith((".uasset", ".umap")) and path not in needed:
                raise ValueError(f"Unexpected asset, check for studio leakage: {path}")
            if not path.endswith((".uasset", ".ubulk")):
                continue
            assert (
                path not in files
                and ".." not in path
                and 0 < int(line["CompressedSize"]) <= int(line["Size"])
            )
            files[path] = line
    if needed - set(files):
        raise ValueError(sorted(needed - set(files)))
    run(toc, "-Extract", out, "-Filter=*TheGenie*")
    for name, line in files.items():
        asset = out / "Unmatched/Content" / name
        if name.endswith(".uasset"):
            chunks = (asset.with_suffix(".uheader"), asset.with_suffix(".uexp"))
        else:
            chunks = (asset,)
        assert sum(p.stat().st_size for p in chunks) == int(line["Size"]), name
        h = blake3()
        for p in chunks:
            h.update(p.read_bytes())
        assert "0x" + h.hexdigest(length=20) == line["Hash"].lower(), name
    data = dict(
        status="PASS",
        runtime_sha256=checks.report("board_unreal")["runtime_sha256"],
        exe_sha256=hashlib.sha256(
            (stage / "Unmatched/Binaries/Win64/Unmatched.exe").read_bytes()
        ).hexdigest(),
        meshes=len(pc.GAME_MESHES),
        studio_meshes=0,
        model_packages=len(model),
        voice_packages=len(audio),
        payloads=len(files),
        bytes_on_disk=sum(int(r["CompressedSize"]) for r in files.values()),
    )
    print(data)
    data["hashes"] = {k: files[k]["Hash"] for k in sorted(files)}
    (pc.WORK / "game_cook.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    with TemporaryDirectory(dir=pc.BASE / "scratch") as tmp:
        audit(Path(sys.argv[1]).resolve(), Path(tmp))
