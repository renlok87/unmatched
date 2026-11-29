"""Duplicate exact corrected archives at the runtime names and compare native poses."""
import hashlib
import json
import math
import os
from pathlib import Path
import unreal as ue

ROOT = Path(__file__).resolve().parent
PREFIX = "/Game/PipelineCandidates/Kakodaemon"
BODY = PREFIX + "/TabletopMetal/Meshes/SK_Kakodaemon_TabletopMetal"
RIG = PREFIX + "/Rig/SK_Kakodaemon_Skeleton"
CLIPS = PREFIX + "/H2Anim/AM_Kakodaemon_"
SOURCES = {'Idle': ['37ce8b4d14a3eadd78fca58fc727b4110490357aa38b421667a89b3e4ea69d64', 60], 'LungeAttack': ['0df84b1a219678a1343c2c2570b713448ad9bbdac8a695480a96f391db738182', 14], 'HitReact': ['f1e8eee5e153d41fdc3e6a3d37c3c03b1aa60aa9714dce6492ea437ea857d7b3', 12], 'DeathSettle': ['c7965ed1718911314a84b897849687b50412e0cc554417aac30b9a8aebea757f', 21]}
BONES = ('root', 'smoke', 'spine', 'head', 'arm_upper_R', 'arm_lower_R', 'hand_R', 'arm_upper_L', 'arm_lower_L', 'hand_L')
BASE = {BODY: 'afb41f7c18a2a657f7e30474d0fdaac3b2606d6e676f222b42d66b2f81327e02', RIG: '654814ce51b29a44e861b80ea9d5495561d0d92396a20023e85ff6dcf347b69f', **{CLIPS + role + "_FlowCueTrial": row[0] for role, row in SOURCES.items()}}
BOARD_EVIDENCE = {'receiptSHA256': '380403dfaf11029483085b8b66b9994cd53f338a1e55bea9d2c3616394319140', 'boardPassed': ['marmoreal', 'sarpedon'], 'exactAuditedMeshAndSkeleton': {'TabletopMetal/Meshes/SK_Kakodaemon_TabletopMetal': 'afb41f7c18a2a657f7e30474d0fdaac3b2606d6e676f222b42d66b2f81327e02', 'Rig/SK_Kakodaemon_Skeleton': '654814ce51b29a44e861b80ea9d5495561d0d92396a20023e85ff6dcf347b69f'}, 'stockIdleUsedForSourceTrialBaselineSHA256': '751cf7827b00dd77e5a9f167048fe5e805b1f3ce14c9e36e855756872bacc36e', 'stockPedestalPackageSHA256': '1e2dd607e4f68d91d0e3c39e9d7cde1628709833c18bd8df7bdbaf5919260a63'}
AL = ue.AnimationLibrary
ASSET = ue.EditorAssetLibrary
POSE = ue.AnimPoseExtensions


def relative(path):
    return path.removeprefix("/Game/") + ".uasset"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inventory(outputs):
    content = ROOT / "Content"
    found = {p.relative_to(content).as_posix():sha(p) for p in content.rglob("*.uasset")}
    result = {role:found.pop(relative(CLIPS+role)) for role in SOURCES} if outputs else {}
    assert found == {relative(key):value for key,value in BASE.items()}, found
    return result


def require(path, kind):
    asset = ue.load_asset(path)
    assert isinstance(asset, kind), (path, asset)
    return asset


def transform(t):
    return tuple(tuple(float(getattr(v,c)) for c in chars) for v,chars in (
        (t.translation,"xyz"),(t.rotation,"xyzw"),(t.scale3d,"xyz")))


def compare(source, target, mesh, skel, intervals):
    clips = (source,target)
    assert all(c.get_editor_property("skeleton") == skel for c in (*clips,mesh))
    assert all(AL.get_num_frames(c)==intervals and AL.get_num_keys(c)==intervals+1 for c in clips)
    duration = AL.get_sequence_length(target)
    dt = AL.get_time_at_frame(target,1)
    assert duration == AL.get_sequence_length(source) and abs(duration-intervals/24)<1e-6
    assert dt == AL.get_time_at_frame(source,1) and abs(dt-1/24)<1e-6
    assert all(not AL.get_animation_notify_events(c) and c.get_editor_property("force_root_lock")
               and not c.get_editor_property("enable_root_motion") for c in clips)
    tracks = [tuple(map(str,AL.get_animation_track_names(c))) for c in clips]
    assert tracks[0] == tracks[1] and set(map(str.lower, tracks[0])) == set(map(str.lower, BONES))
    opts = ue.AnimPoseEvaluationOptions()
    for name,value in {"optional_skeletal_mesh":mesh,"should_retarget":False,"extract_root_motion":False,
                       "incorporate_root_motion_into_pose":True}.items():
        opts.set_editor_property(name,value)
    signatures = [hashlib.sha256(),hashlib.sha256()]
    for sample in range(intervals*4+1):
        if sample % 4 == 0:
            a,b = (POSE.get_anim_pose_at_frame(c,sample//4,opts) for c in clips)
        else:
            a,b = (POSE.get_anim_pose_at_time(c,duration*sample/(intervals*4),opts) for c in clips)
        bones = tuple(map(str,POSE.get_bone_names(a)))
        assert set(bones) == set(BONES) and bones == tuple(map(str,POSE.get_bone_names(b)))
        for name in bones:
            for space in (ue.AnimPoseSpaces.LOCAL,ue.AnimPoseSpaces.WORLD):
                ta,tb = (transform(POSE.get_bone_pose(p,name,space)) for p in (a,b))
                assert ta == tb, (sample,name,space,ta,tb)
                for signature,t in zip(signatures,(ta,tb)):
                    signature.update(repr(t).encode("ascii"))
    assert signatures[0].hexdigest() == signatures[1].hexdigest()
    return {
        "source":source.get_path_name(),"gamePath":target.get_path_name(),"bones":len(tracks[0]),
        "intervals":intervals,"keys":intervals+1,"seconds":duration,"fps":1.0/dt,"notifyCount":0,
        "poseSamplesInLocalAndWorld":intervals*4+1,"identicalTransforms":True,"sampledPoseSHA256":signatures[0].hexdigest(),
    }


def main():
    descriptor = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.get_project_file_path())).resolve()
    assert ROOT.parent.name == "kakodaemon-four-clips-board-preflight" and descriptor == ROOT/"CreatureMotionPreview.uproject"
    phase = os.environ["KAKODAEMON_BOARD_ADAPTER_PHASE"]
    assert phase in {"import","readback"}
    old = inventory(phase=="readback")
    mesh,skel = require(BODY,ue.SkeletalMesh),require(RIG,ue.Skeleton)
    results={}
    for role,(source_hash,intervals) in SOURCES.items():
        original,destination = CLIPS+role+"_FlowCueTrial",CLIPS+role
        archived = require(original,ue.AnimSequence)
        if phase == "import":
            assert not ASSET.does_asset_exist(destination)
            runtime = ASSET.duplicate_asset(original,destination)
            assert isinstance(runtime,ue.AnimSequence), runtime
        else:
            runtime = require(destination,ue.AnimSequence)
        assert archived.get_path_name() == f"{original}.{original.rsplit('/', 1)[-1]}"
        assert runtime.get_path_name() == f"{destination}.{destination.rsplit('/', 1)[-1]}"
        result = compare(archived,runtime,mesh,skel,intervals)
        if phase == "import":
            assert ASSET.save_loaded_asset(runtime,only_if_is_dirty=False)
        result.update(sourceArchiveSHA256=source_hash,packageSHA256=sha(ROOT/"Content"/relative(destination)))
        results[role]=result
    hashes = inventory(True)
    assert hashes == {key:r["packageSHA256"] for key,r in results.items()}
    if old:
        original = json.loads((ROOT/"unreal-import.json").read_bytes())
        assert original["processId"] != os.getpid() and original["clips"]==results and old==hashes
    report={"status":"pass","phase":phase,"processId":os.getpid(),"boardPackageSHA256":hashes,
            "exactSourcePackageSHA256":BASE,"clips":results,
            "priorBoardEvidence": BOARD_EVIDENCE, "boardExecutionsThisStep": 0,
            "totalQuarterPoses": sum(row["poseSamplesInLocalAndWorld"] for row in results.values()),
            "totalBoneSpaceComparisons": sum(2 * row["bones"] * row["poseSamplesInLocalAndWorld"]
                                             for row in results.values())}
    (ROOT/f"unreal-{phase}.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    ue.log(f"KAKODAEMON_BOARD_ADAPTER_{phase.upper()}_PASS")


if __name__ == "__main__":
    main()
