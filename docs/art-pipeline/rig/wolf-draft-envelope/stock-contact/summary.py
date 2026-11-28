"""Verify the stock Wolf authored run and its forced-pin negative control."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def read(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


def digest(name):
    with (ROOT / name).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    prep = read("prep-readback.json")
    authored = read("contacts-authored.json")
    control = read("contacts-overpinned.json")
    exits = read("exit-codes.json")
    assert authored["height_m"] == control["height_m"]
    assert authored["frames"] == control["frames"] == 60
    assert exits["authored"] == int(bool(authored["fails"]))
    assert exits["overpinned"] == 1
    assert set(control["fails"]) - set(authored["fails"]) == {"support_slide_fore_paw.L"}
    assert set(authored["fails"]) <= set(control["fails"])
    authored_checks = {check["check"]: check for check in authored["checks"]}
    control_checks = {check["check"]: check for check in control["checks"]}
    assert set(authored_checks) == set(control_checks)
    assert [
        check for check in authored_checks if authored_checks[check] != control_checks[check]
    ] == ["support_slide_fore_paw.L"]
    for name, row in zip(("authored", "overpinned"), (authored, control), strict=True):
        assert row["result"] == ("fail" if exits[name] else "pass")
    for positive, negative in zip(authored["per_frame"], control["per_frame"], strict=True):
        assert positive["f"] == negative["f"]
        if positive["f"] == 40:
            negative = dict(negative)
            negative["support_slide"] = dict(negative["support_slide"])
            assert negative["support_slide"].pop("fore_paw.L") > 0.005
        assert positive == negative
    supports = {}
    for bone, patch in prep["supports"].items():
        row = authored_checks["support_slide_" + bone]
        assert row["support_vertices"] == patch["selected_sole_vertices"]
        assert row["pinned_frames"] == sum(end - start + 1 for start, end in patch["pin_frames"])
        supports[bone] = {
            "status": row["status"],
            "max_drift_uu": row["max_of_height"] * authored["height_m"] * 100,
            "threshold_uu": row["tol"] * authored["height_m"] * 100,
            "peak_frame_zero_indexed": row["frame"],
            "pinned_native_frames": [[start + 1, end + 1] for start, end in patch["pin_frames"]],
            "pinned_frame_count": row["pinned_frames"],
            "vertices": row["support_vertices"],
        }
    control_row = control_checks["support_slide_fore_paw.L"]
    assert control_row["frame"] == 40
    result = {
        "schema": "unmatched.wolf-draft-stock-contact-audit/1",
        "source_fbx": prep["source_fbx"],
        "source_fbx_sha256": prep["source_sha256"],
        "pedestal_fbx_sha256": prep["base_sha256"],
        "pedestal_max_readback_displacement_m": prep["base_world_max_readback_vertex_delta_m"],
        "blender": prep["blender"],
        "frames": authored["frames"],
        "exits": exits,
        "passes": [row["check"] for row in authored["checks"] if row["status"] == "pass"],
        "warnings": [row["check"] for row in authored["checks"] if row["status"] == "warn"],
        "authored_failures": authored["fails"],
        "overpinned_failures": control["fails"],
        "supports": supports,
        "control": {
            "bone": control_row["bone"],
            "native_frame": control_row["frame"] + 1,
            "max_drift_uu": control_row["max_of_height"] * control["height_m"] * 100,
            "threshold_uu": control_row["tol"] * control["height_m"] * 100,
            "all_other_measurements_identical": True,
        },
        "authored_skin_stretch": authored_checks["skin_stretch"],
        "checksums_sha256": {
            name: digest(name) for name in (
                "prepare-inputs.py", "prep-readback.json", "clip-contact-spec.json",
                "clip-contact-spec-negative.json", "contacts-authored.json", "contacts-overpinned.json",
            )
        },
    }
    output = json.dumps(result, ensure_ascii=False, indent=2)
    (ROOT / "summary.json").write_text(output + "\n", encoding="utf-8", newline="\n")
    print(output)


if __name__ == "__main__":
    main()
