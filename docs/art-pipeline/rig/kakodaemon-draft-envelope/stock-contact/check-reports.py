"""Verify that one deliberate false anchor is the only difference between both reports."""

import argparse
import hashlib
import json
from pathlib import Path


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def checks(report):
    return {check["check"]: check for check in report["checks"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence", type=Path)
    opts = parser.parse_args()
    root = opts.evidence
    prep = read(root / "prep-readback.json")
    authored = read(root / "contacts-authored.json")
    control = read(root / "contacts-hand-overpinned.json")
    assert prep["anchors_identical_to_export_probe"]
    assert authored["result"] == "pass" and not authored["fails"]
    assert control["result"] == "fail" and control["fails"] == ["support_slide_hand.R"]
    assert authored["frames"] == control["frames"] == 85
    assert authored["base"] == control["base"] and authored["base_top"] == control["base_top"]
    assert authored["height_m"] == control["height_m"]
    author_checks, control_checks = checks(authored), checks(control)
    false_support = control_checks.pop("support_slide_hand.R")
    assert author_checks == control_checks
    assert {item["status"] for item in author_checks.values()} <= {"pass", "info"}

    anchor = author_checks["support_slide_root"]
    assert anchor["status"] == "pass" and anchor["max_of_height"] == 0
    assert anchor["support_vertices"] == prep["anchor_count"] == 245650
    assert anchor["pinned_frames"] == authored["frames"]
    assert false_support["status"] == "fail" and false_support["pinned_frames"] == 1
    assert false_support["frame"] == prep["negative"]["frame_index"] == 10
    assert false_support["support_vertices"] > 0

    for original, changed in zip(authored["per_frame"], control["per_frame"], strict=True):
        if original["f"] == false_support["frame"]:
            extra = changed["support_slide"].pop("hand.R")
            assert extra > false_support["tol"]
        assert original == changed

    height_uu = authored["height_m"] * 100
    receipt = {
        "schema": "unmatched.kakodaemon-draft-stock-contact-audit/1",
        "draft_motion_fbx_sha256": prep["source_sha256"],
        "pedestal_reference_fbx_sha256": prep["pedestal_surface"]["sha256"],
        "basis": "Stock per-frame contact measurements on the fused 1b draft.",
        "frame_count": authored["frames"],
        "body_height_uu": height_uu,
        "anchor": {
            "vertices": anchor["support_vertices"],
            "vertices_above_source_pedestal_cut": prep["anchor_vertices_above_pedestal_cut"],
            "maximum_drift_uu": anchor["max_of_height"] * height_uu,
            "threshold_uu": anchor["tol"] * height_uu,
        },
        "negative": {
            "false_support": "hand.R",
            "native_frame": prep["negative"]["native_frame"],
            "stock_frame_index": false_support["frame"],
            "vertices": false_support["support_vertices"],
            "maximum_drift_uu": false_support["max_of_height"] * height_uu,
            "threshold_uu": false_support["tol"] * height_uu,
            "all_other_checks_and_frames_identical": True,
        },
        "reference_base_top_cm": authored["base_top"]["top_cm"],
        "sha256": {
            name: sha256(root / name) for name in (
                "prepare-inputs.py", "prep-readback.json", "contacts-authored.json",
                "contacts-hand-overpinned.json",
            )
        },
    }
    encoded = json.dumps(receipt, indent=2) + "\n"
    (root / "summary.json").write_text(encoded, encoding="utf-8", newline="\n")
    print(encoded, end="")


if __name__ == "__main__":
    main()
