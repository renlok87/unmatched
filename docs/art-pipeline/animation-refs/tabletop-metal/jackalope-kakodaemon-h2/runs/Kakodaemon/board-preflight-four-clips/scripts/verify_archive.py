'''Verify the archived packages and cross-check the native Unreal receipts.'''
import argparse
import hashlib
import json
from pathlib import Path

ARCHIVE = Path(__file__).resolve().parents[1]

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def load(path):
    return json.loads(path.read_bytes())

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, help="Optional full checkout to verify the frozen body and skeleton")
    args = parser.parse_args()
    manifest = load(ARCHIVE / "run.json")
    assert manifest["status"] == "pass" and manifest["boardExecutionsThisStep"] == 0
    for relative, entry in manifest["files"].items():
        path = (ARCHIVE / relative).resolve()
        assert path.is_relative_to(ARCHIVE)
        assert path.stat().st_size == entry["bytes"] and digest(path) == entry["sha256"], path

    verified = load(ARCHIVE / "preflight-verified.json")
    assert verified["sourceReceiptSHA256"] == manifest["sourcePreflightReceiptSHA256"]
    imported = load(ARCHIVE / "unreal-import.json")
    reopened = load(ARCHIVE / "unreal-readback.json")
    assert imported["status"] == reopened["status"] == "pass"
    assert imported["processId"] != reopened["processId"]
    assert imported["clips"] == reopened["clips"]
    assert digest(ARCHIVE / "unreal-import.json") == verified["importReceiptArchiveSHA256"]
    assert digest(ARCHIVE / "unreal-readback.json") == verified["independentReadbackReceiptArchiveSHA256"]
    assert verified["importReceiptSHA256"] == manifest["files"]["unreal-import.json"]["sourceSHA256"]
    assert verified["independentReadbackReceiptSHA256"] == manifest["files"]["unreal-readback.json"]["sourceSHA256"]
    assert digest(ARCHIVE / manifest["priorBoardReceipt"]["file"]) == manifest["priorBoardReceipt"]["sha256"]
    assert all(report["boardExecutionsThisStep"] == 0 for report in (imported, reopened, verified))
    for role, row in verified["clips"].items():
        proof = reopened["clips"][role]
        assert proof["identicalTransforms"] and proof["bones"] == 10
        assert proof["poseSamplesInLocalAndWorld"] == row["intervals"] * 4 + 1
        assert proof["gamePath"] == row["asset"] and proof["packageSHA256"] == row["sha256"]
        assert digest(ARCHIVE / row["file"]) == row["sha256"]
        assert digest(ARCHIVE / row["archiveTrial"]) == proof["sourceArchiveSHA256"] == row["archiveTrialSHA256"]
    assert verified["totalQuarterPoses"] == reopened["totalQuarterPoses"] == 432
    assert verified["totalBoneSpaceComparisons"] == reopened["totalBoneSpaceComparisons"] == 8640
    if args.repo:
        for ref in manifest["frozenProjectInputs"].values():
            path = args.repo / ref["repositoryPath"]
            assert digest(path) == ref["sha256"], path
    print(f"{len(verified['clips'])} packets, {len(manifest['files'])} catalogued files, 432 quarter poses")

if __name__ == "__main__":
    main()
