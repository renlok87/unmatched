"""Validate the portable Jackalope HitReact and DeathSettle board archive."""
import hashlib
import json
from pathlib import Path
import re

root = Path(__file__).resolve().parent
read = lambda path: json.loads((root/path).read_bytes())
digest = lambda path: hashlib.sha256((root/path).read_bytes()).hexdigest()
manifest=read("archive-sha256.json")
expected=manifest["archiveFilesSHA256"]
assert set(expected)|{"archive-sha256.json"}=={p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
for name,sha in expected.items():
    assert (root/name).resolve().is_relative_to(root)
    assert digest(name)==sha,name
for name in (*expected,"archive-sha256.json"):
    if Path(name).suffix in {".json",".txt",".md",".py"}:
        content=(root/name).read_bytes()
        assert not content.startswith(b"\xef\xbb\xbf") and b"\r" not in content,name

report=read("board-verification.json")
assert report["status"]=="pass" and report["boardRuns"]==2 and report["stockScale"]==1.6
assert report["rawMeasuredPedestalRadiusUU"]==33.60000045884473 and not report["combinedAssemblyStrictRadiusPass"]
swap=read("board-swap-receipt.json")
assert digest("board-swap-receipt.json")==report["stageAndRollbackSHA256"]
assert swap["status"]=="pass" and swap["trials"]==[{"board":b,"exit":0} for b in ("marmoreal","sarpedon")]
assert digest("unreal-readback.json")==report["gameNameAdapterReadbackSHA256"] and read("process-cleanup.json")["privateClientProcessesRemaining"]==0
raw_frames={"HitReact":[0,2,4,7,10],"DeathSettle":[0,4,10,16,21]}
proof=read("unreal-readback.json")
for role,frames in raw_frames.items():
    clip=proof["clips"][role]
    assert clip["identicalTransforms"] and clip["intervals"]==frames[-1] and clip["poseSamplesInLocalAndWorld"]==4*frames[-1]+1
    part=f"runtime-packages/AM_TheJackalope_{role}.uasset"
    assert digest(part)==report["runtimePackageSHA256"][role]==clip["packageSHA256"]
pngs=0
for board,row in report["boards"].items():
    assert digest(row["traceExcerpt"])==row["traceExcerptSHA256"]
    content=(root/row["traceExcerpt"]).read_text(encoding="utf-8")
    assert "scale=1.6000" in content and "clips=4/4" in content and "BENCH done views=2 poses=10" in content
    assert re.fullmatch(r"[a-f0-9]{64}",row["traceSHA256"])
    for role,frames in raw_frames.items():
        clip=row["clips"][role]
        assert clip["frames"]==frames and len(clip["files"])==10
        img=clip["contactSheet"]
        assert digest(img["file"])==img["sha256"] and (root/img["file"]).stat().st_size==img["bytes"]
        for raw in clip["files"].values():
            assert re.fullmatch(r"[a-f0-9]{64}",raw["pngSHA256"])
            assert re.fullmatch(r"[a-f0-9]{64}",raw["decodedBGRASHA256"])
            assert raw["filename"] in content and raw["decodedBGRASHA256"] in content
            pngs+=1
assert pngs==40
print(f"Verified {len(expected)+1} archive files, {pngs} source PNG digests, two restored private board runs.")
