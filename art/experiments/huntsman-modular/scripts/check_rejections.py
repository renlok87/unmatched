"""Challenge the packaged match verifier with in-memory mutations of a real hit capture."""

from pathlib import Path
import argparse
import re

import match_check


def challenge(out):
    trace = (out / "contact/bench.trace.log").read_text("utf-8-sig")
    match_check.verify_trace(out, "contact", trace)
    rejected = []

    def reject(tag, old, new, reason):
        if old not in trace:
            raise ValueError(f"Missing source for mutation {tag}")
        try:
            match_check.verify_trace(out, "contact", trace.replace(old, new))
        except ValueError as exc:
            if reason not in str(exc):
                raise
            rejected.append(tag)
        else:
            raise AssertionError(f"Unexpected acceptance of {tag}")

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
    return rejected


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path, help="Capture directory from match_check.py containing the contact run")
    cases = challenge(parser.parse_args().out)
    print(f"Rejected all {len(cases)} damaged traces")
