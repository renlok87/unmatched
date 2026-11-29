"""Validate the portable Kakodaemon four-clip private board archive."""
import hashlib
import json
from pathlib import Path
import re

root=Path(__file__).resolve().parent
read=lambda p:json.loads((root/p).read_bytes())
sha=lambda p:hashlib.sha256((root/p).read_bytes()).hexdigest()
files=read("archive-sha256.json")["archiveFilesSHA256"]
assert set(files)|{"archive-sha256.json"}=={p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
for name,expected in files.items():
    assert (root/name).resolve().is_relative_to(root) and sha(name)==expected,name
for name in (*files,"archive-sha256.json"):
    if Path(name).suffix in {".json",".txt",".md",".py"}:
        raw=(root/name).read_bytes()
        assert not raw.startswith(b"\xef\xbb\xbf") and b"\r" not in raw,name
report=read("board-verification.json")
assert report["status"]=="pass" and report["boardRuns"]==2 and report["observedScale"]==72/46
assert sha("board-swap-receipt.json")==report["stageAndRollbackSHA256"]
assert sha("preflight-verified.json")==report["preflightVerifiedSHA256"]
assert sha("unreal-readback.json")==report["independentUEReadbackSHA256"]
assert read("process-cleanup.json")["privateClientProcessesRemaining"]==0
proof=read("preflight-verified.json")
assert proof["status"]=="pass" and proof["totalQuarterPoses"]==432
swap=read("board-swap-receipt.json")
assert swap["status"]=="pass" and swap["trials"]==[{"board":b,"exit":0} for b in ("marmoreal","sarpedon")]
frames={"Idle":[0,12,24,47,60],"LungeAttack":[0,3,7,13,14],"HitReact":[0,3,4,9,12],"DeathSettle":[0,4,10,16,21]}
for role,samples in frames.items():
    row=proof["clips"][role]
    part=f"runtime-packages/AM_Kakodaemon_{role}.uasset"
    assert row["intervals"]==samples[-1] and row["poseSamplesInLocalAndWorld"]==4*samples[-1]+1
    assert sha(part)==report["runtimePackageSHA256"][role]==row["sha256"]
    assert swap["testedPackages"][row["relativeProjectPackage"]]==row["sha256"]
count=0
for board,row in report["boards"].items():
    assert sha(row["traceExcerpt"])==row["traceExcerptSHA256"]
    assert re.fullmatch(r"[a-f0-9]{64}",row["traceSHA256"])
    content=(root/row["traceExcerpt"]).read_text(encoding="utf-8")
    assert "scale=1.5652" in content and "clips=4/4" in content and "BENCH done views=2 poses=20" in content
    for role,samples in frames.items():
        clip=row["clips"][role]
        assert clip["frames"]==samples and len(clip["files"])==10
        image=clip["contactSheet"]
        assert sha(image["file"])==image["sha256"] and (root/image["file"]).stat().st_size==image["bytes"]
        for raw in clip["files"].values():
            assert re.fullmatch(r"[a-f0-9]{64}",raw["pngSHA256"])
            assert re.fullmatch(r"[a-f0-9]{64}",raw["decodedBGRASHA256"])
            assert raw["filename"] in content and raw["decodedBGRASHA256"] in content
            count+=1
assert count==80
print(f"Verified {len(files)+1} archive files, {count} source PNG digests, two restored private board runs.")
