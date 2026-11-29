'''Offline verification of the Wolf HitReact archive and its frozen inputs.'''
import argparse
import hashlib
import json
from pathlib import Path

archive = Path(__file__).resolve().parents[1]

def load(path):
    return json.loads(path.read_bytes())

def check(path, sha):
    assert hashlib.sha256(path.read_bytes()).hexdigest() == sha, path

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True, help="full checkout with frozen inputs")
    repo = parser.parse_args().repo.resolve(strict=True)
    run = load(archive / "run.json")
    replay = load(archive / "replay-inputs.json")
    for rel, record in run["files"].items():
        path = (archive / rel).resolve(strict=True)
        assert path.is_relative_to(archive) and path.stat().st_size == record["bytes"]
        check(path, record["sha256"])
    for rel, sha in (replay["offlineGeometry"] | replay["repositoryTools"]).items():
        check(repo / rel, sha)
    for rel, sha in replay["canonicalUELocalPackages"].items():
        check(repo / replay["canonicalUERoot"] / rel, sha)
    for ref in ("sourceReview", "sourceClip"):
        check(repo / run[ref]["path"], run[ref]["sha256"])
    skin = load(archive / "unreal-skinned-readback.json")
    assert (skin["status"], len(skin["quarterFrames"])) == ("pass", 41)
    assert run["packageSHA256"] == skin["packageSHA256"]
    assert run["deckPenetrationLowerBoundUU"] <= skin["geometry"]["minDeckClearanceUU"] < 0
    assert run["maximumPlantedPawDriftUU"] == max(skin["geometry"]["maxPawDriftUU"].values()) > 0
    print(f"{len(run['files'])} hashed files, exact frozen inputs and 41 quarter poses")

if __name__ == "__main__":
    main()
