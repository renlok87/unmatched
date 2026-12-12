"""Challenge the packaged match verifier with in-memory mutations of real captures."""

from pathlib import Path
import argparse
import re

import match_check


def challenge(out):
    trace = (out / "contact/bench.trace.log").read_text("utf-8-sig")
    match_check.verify_trace(out, "contact", trace)
    rejected = []

    def check_rejected(tag, run, damaged, reason):
        try:
            match_check.verify_trace(out, run, damaged)
        except ValueError as exc:
            if reason not in str(exc):
                raise
            rejected.append(tag)
        else:
            raise AssertionError(f"Unexpected acceptance of {tag}")

    def reject(tag, old, new, reason):
        if old not in trace:
            raise ValueError(f"Missing source for mutation {tag}")
        check_rejected(tag, "contact", trace.replace(old, new), reason)

    checksum = re.search(r"SHOT captured .* sha256=([0-9a-f]{64}) order=BGRA saved=1", trace).group(1)
    reject(
        "grey_topology",
        "surface=map-image",
        "surface=map-image refused=map-image assets missing=3",
        "refused=map-image",
    )
    reject("missing_actor", "fighters=6 mapped=6 v2=6", "fighters=6 mapped=6 v2=5", "Missing figure")
    reject("incomplete_clip_set", "clips=7/7", "clips=6/7", "classic")
    reject("wrong_costume", "skin=classic", "skin=camp_hatless", "classic")
    reject("missing_team_ring", "team ring fighter=f-1-sk0", "hidden fighter=f-1-sk0", "Team ring")
    reject("studio_body", "mesh=SK_Huntsman_Body_Board ", "mesh=SK_Huntsman_Body ", "Click capsule")
    reject("missing_physics", "physicsAsset=1 radius=", "physicsAsset=0 radius=", "Click capsule")
    radius = re.search(r"click capsule fighter=f-1-sk0 .*?radius=([\d.]+)", trace).group(1)
    reject("empty_click_target", f"radius={radius} halfHeight=", "radius=0.0 halfHeight=", "Capsule bounds")
    reject("key_light_leak", "pedestal=0", "pedestal=1", "Character light")
    reject("missing_hit_flash", "flash=1.00", "flash=0.00", "hit")
    reject("wrong_clip", "asset=Anim_Huntsman_HitReact", "asset=Anim_Huntsman_DefenseBlock", "HitReact")
    reject("wrong_pose", "frame=5 t=0.208", "frame=6 t=0.250", "HitReact")
    reject("root_drift", "rootDeltaUU=0.00", "rootDeltaUU=1.00", "rootDeltaUU=1")
    reject("unconfirmed_save", "SHOT captured", "SHOT pending", "bench-K2x2.5-HitReact")
    reject("wrong_pixels", checksum, "0" * 64, "bench-K2x2.5-HitReact")
    reject("wrong_render_profile", "reference=1", "reference=0", "Render profile")
    reject("wrong_prop_count", "props=1 yaw=", "props=11 yaw=", "classic")
    reject("fake_clip_total", "clips=7/7", "clips=7/77", "classic")
    reject("wide_facing_cap", "cap=15", "cap=150", "Rest angle")
    off = re.search(r"FACING fighter=f-1-sk0 .*?off=(-?\d+) ", trace).group(1)
    reject("excessive_turn", f"off={off} ", "off=75 ", "Rest angle")
    reject(
        "wrong_event_asset", "anim fighter=f-1-sk0 clip=HitReact ", "anim fighter=f-1-sk0 clip=Victory ", "HitReact"
    )
    reject("wrong_renderer", "RENDER tag=SHOT rhi=D3D12", "RENDER tag=SHOT rhi=Null", "Render profile")
    reject(
        "wrong_view_count",
        "BENCH done views=1 poses=1",
        "BENCH done views=0 poses=0",
        "Incomplete or repeated bench",
    )
    reject("mixed_runs", "BENCH done ", "BENCH done views=1 poses=1\nBENCH done ", "Incomplete or repeated bench")
    trigger = "ARTPREVIEW clippose fighter=f-1-sk0"
    reject(
        "overwritten_animation",
        trigger,
        "ARTPREVIEW anim fighter=f-1-sk0 clip=Idle asset=Anim_Huntsman_Idle\n" + trigger,
        "HitReact",
    )
    reject("wrong_camera", "BENCH measure view=K2x2.5 ", "BENCH measure view=K1 ", "Wrong camera")
    reject("conflicting_props", "props=1 yaw=", "props=1 props=11 yaw=", "classic")
    measure = "BENCH measure view=K2x2.5 "
    reject(
        "rebound_during_hold",
        measure,
        "ARTPREVIEW anim fighter=f-1-sk0 clip=Idle asset=Anim_Huntsman_Idle\n" + measure,
        "bench-K2x2.5-HitReact",
    )
    shot = re.search(r"SHOT captured [^\n]+", trace).group()
    premature = trace.replace(shot, "").replace(measure, shot + "\n" + measure)
    check_rejected("premature_capture", "contact", premature, "bench-K2x2.5-HitReact")
    forest = out / "forest/bench.trace.log"
    if forest.is_file():
        # All filenames and hashes are authentic, but Idle was saved during Walk.
        poses = forest.read_text("utf-8-sig")
        match_check.verify_trace(out, "forest", poses)
        shots = re.findall(r"SHOT captured [^\n]+", poses)
        delayed = poses.replace(shots[0], "").replace(shots[2], shots[0] + "\n" + shots[2])
        check_rejected("late_capture", "forest", delayed, "bench-K1-Idle")
    return rejected


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path, help="Capture directory from match_check.py containing the contact run")
    cases = challenge(parser.parse_args().out)
    print(f"Rejected all {len(cases)} damaged traces")
