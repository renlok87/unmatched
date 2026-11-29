"""Check the portable private Unreal pose evidence against its archived SHA-256s."""
import hashlib
import json
from pathlib import Path
import re

root=Path(__file__).resolve().parent
read=lambda key:json.loads((root/key).read_bytes())
sha=lambda key:hashlib.sha256((root/key).read_bytes()).hexdigest()
files=read("archive-sha256.json")["archiveFilesSHA256"]
assert set(files)|{"archive-sha256.json"}=={p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
for name,value in files.items():
    assert (root/name).resolve().is_relative_to(root) and sha(name)==value,name
for name in (*files,"archive-sha256.json"):
    if Path(name).suffix in {".json",".txt",".md",".py"}:
        raw=(root/name).read_bytes()
        assert not raw.startswith(b"\xef\xbb\xbf") and b"\r" not in raw,name
report=read("board-verification.json")
assert report["status"]=="pass" and report["boardRuns"]==2
key,clip=report["hero"],report["clip"]
frames={("TheJabberwock","DeathSettle"):[0,4,10,16,21],("Wolf","HitReact"):[0,4,5,9,10]}[(key,clip)]
asset=f"AM_{key}_{clip}.uasset"
assert sha(f"runtime-package/{asset}")==report["testedMotionPackageSHA256"]
assert sha("unreal-readback.json")==report["nativeReadbackSHA256"]
assert sha("unreal-skinned-readback.json")==report["skinnedReadbackSHA256"]
assert sha("board-swap-receipt.json")==report["stageAndRollbackSHA256"]
assert read("process-cleanup.json")["privateClientProcessesRemaining"]==0
for evidence in ("unreal-readback.json","unreal-skinned-readback.json"):
    data=read(evidence)
    assert data["status"]=="pass" and data["packageSHA256"]==report["testedMotionPackageSHA256"]
swap=read("board-swap-receipt.json")
assert swap["status"]=="pass" and swap["trials"]==[{"board":b,"exit":0} for b in ("marmoreal","sarpedon")]
assert swap["testedPackages"][f"Content/PipelineCandidates/{key}/H2Anim/{asset}"]==report["testedMotionPackageSHA256"]
assert all(swap["testedPackages"][p]==d for p,d in report["bodyAndRigAndFourClipsSHA256"].items())
if "cacheRecovery" in report:
    attempt=report["cacheRecovery"]
    assert attempt["firstSarpedonBenchExit"]==1
    assert swap["cacheRecovery"]["retryExtraArgs"]==attempt["retryExtraArgs"]
    for key_name in ("initialSwap","retrySwap","cacheLogExcerpt"):
        item=attempt[key_name]
        assert sha(item["file"])==item["sha256"]
        assert swap["cacheRecovery"][key_name]["sha256"]==item["sourceSHA256"]
    initial=read(attempt["initialSwap"]["file"])
    retry=read(attempt["retrySwap"]["file"])
    assert initial["status"]=="partial" and initial["trials"]==[{"board":"marmoreal","exit":0},{"board":"sarpedon","exit":1}]
    assert retry["status"]=="pass" and retry["trials"]==[{"board":"sarpedon","exit":0}]
    for field in ("restoredStock","protectedPackages","testedPackages","removedTrialOnly","registryTrial"):
        assert initial[field]==retry[field]==swap[field], field
    excerpt=(root/attempt["cacheLogExcerpt"]["file"]).read_text(encoding="utf-8")
    assert "no writable nodes" in excerpt and "Writable" in excerpt
pngs=0
for board,capture in report["boards"].items():
    assert sha(capture["traceExcerpt"])==capture["traceExcerptSHA256"]
    assert re.fullmatch(r"[a-f0-9]{64}",capture["traceSHA256"])
    text=(root/capture["traceExcerpt"]).read_text(encoding="utf-8")
    assert all(t in text for t in ("clips=4/4","BENCH done views=2 poses=5","rootDeltaUU=0.00"))
    scoped=capture["clips"][clip]
    assert scoped["frames"]==frames and len(scoped["files"])==10
    sheet=scoped["contactSheet"]
    assert sha(sheet["file"])==sheet["sha256"] and (root/sheet["file"]).stat().st_size==sheet["bytes"]
    for raw in scoped["files"].values():
        assert re.fullmatch(r"[a-f0-9]{64}",raw["pngSHA256"])
        assert re.fullmatch(r"[a-f0-9]{64}",raw["decodedBGRASHA256"])
        assert raw["filename"] in text and raw["decodedBGRASHA256"] in text
        pngs+=1
assert pngs==20
print(f"Verified {len(files)+1} archive files, {pngs} source PNG digests, both restored private board runs.")
