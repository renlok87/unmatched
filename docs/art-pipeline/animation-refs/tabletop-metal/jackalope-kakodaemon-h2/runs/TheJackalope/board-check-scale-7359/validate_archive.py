"""Validate the portable private Jackalope scale-confirmation archive."""
import hashlib
import json
from pathlib import Path
import re

root=Path(__file__).resolve().parent
read=lambda p:json.loads((root/p).read_bytes())
sha=lambda p:hashlib.sha256((root/p).read_bytes()).hexdigest()
files=read("archive-sha256.json")["archiveFilesSHA256"]
assert set(files)|{"archive-sha256.json"}=={p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
for name,digest in files.items():
    assert (root/name).resolve().is_relative_to(root) and sha(name)==digest,name
for name in (*files,"archive-sha256.json"):
    if Path(name).suffix in {".json",".txt",".md",".py"}:
        raw=(root/name).read_bytes()
        assert not raw.startswith(b"\xef\xbb\xbf") and b"\r" not in raw,name
report=read("board-verification.json")
assert report["status"]=="pass" and report["boardRuns"]==2 and report["runtimeClipsLoaded"]==4
assert report["registryChanges"]=={"budgetUU":{"previous":73.6,"test":73.59}}
assert sha("render-lod0-footprint.json")==report["archivePedestalRenderLOD0FootprintProofSHA256"]
footprint=read("render-lod0-footprint.json")
assert footprint["renderLOD0"]["vertexCount"]==384 and footprint["assetSHA256"]==report["pedestalPackageSHA256"]
candidate=footprint["candidate73_59"]
assert candidate==report["packageAtBudget73.59"]
assert candidate["pass"] and candidate["radiusUU"]==33.59543618597581 < footprint["allowedRadiusUU"]==33.6
assert candidate["cellDiameterPercent"]==79.98913377613287 < 80 and candidate["scaleBits"]=="3fccc5ad"
assert not report["packageAtBudget73.6"]["pass"]
assert sha("registry-73.59.json")==report["stagedRegistrySHA256"]
[minion]=[r for r in read("registry-73.59.json")["fighters"] if r["key"]=="TheJackalope"]
assert minion["budgetUU"]==73.59 and minion["figureTopUU"]==46
swap=read("board-swap-receipt.json")
assert sha("board-swap-receipt.json")==report["stageAndRollbackSHA256"]
assert read("process-cleanup.json")["privateClientProcessesRemaining"]==0
assert swap["status"]=="pass" and report["observedInClientWindow"]==swap["windowObserved"]
count=0
for board,row in report["boards"].items():
    assert sha(row["traceExcerpt"])==row["traceExcerptSHA256"]
    assert sha(row["contactSheet"])==row["contactSheetSHA256"]
    assert row["boardCellDiameterUU"]==84 and row["renderTraceScaleText"]=="1.5998"
    assert swap["windowObserved"][board]["exactRegistrySHA256"]==report["stagedRegistrySHA256"]
    packs=swap["windowObserved"][board]["boardPackageSHA256"]
    assert all(packs[key]==digest for key,digest in report["unchangedPriorStagePackagesSHA256"].items())
    content=(root/row["traceExcerpt"]).read_text(encoding="utf-8")
    assert all(x in content for x in ("radius=42.0uu","boundsTop=73.59","clips=4/4","BENCH done views=2 poses=1"))
    for raw in row["frames"].values():
        assert re.fullmatch(r"[a-f0-9]{64}",raw["pngSHA256"])
        assert re.fullmatch(r"[a-f0-9]{64}",raw["decodedBGRASHA256"])
        assert raw["filename"] in content and raw["decodedBGRASHA256"] in content
        count+=1
assert count==4
print(f"Verified {len(files)+1} archive files, {count} source PNG digests and both restored private board runs.")
