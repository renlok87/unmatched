"""Verify the proposed Jabberwock family using the project's stock Blender tools."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import sys

RIG = Path("docs/art-pipeline/rig")
SKELETON = "UM_TABLETOP_WINGED_QUADRUPED_24_DRAFT_v1"
CHARACTER = "TheJabberwock"
BASELINE = RIG / "rig-contract.json"
REGRESSION = RIG / "tabletop-creature-contract-r3-review/run-check.py"
VALIDATOR = Path("tools/tripo-pipeline/anim/validate_clip.py")


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def write(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def verify(repo, out, blender, control, normalized, contract):
    checks = read(normalized / "export-readback.json")
    assert checks["family"] == SKELETON
    validator = control["validate"]
    make_case = control["case"]
    date, profile = "2026-11-28", "UM_FBX_v1 proxy"
    asset = checks["mesh"]
    records = {}
    proxy = [make_case("mesh", "proxy", CHARACTER, SKELETON, date, profile,
                       normalized/asset["file"], "--kind=skeletal-mesh")]
    for name, item in checks["clips"].items():
        args = ["--expect-fps=30", f"--expect-duration={item['duration']}",
                f"--clip-role={item['role']}"]
        if item["role"] == "idle":
            args.append("--loop=true")
        expected_warnings = ("visible_pose_change",) if name == "Idle" else ()
        proxy.append(make_case(name, "proxy", CHARACTER, SKELETON, date, profile,
                               normalized/item["file"], *args, required_warnings=expected_warnings))
    bad = checks["negative"]
    proxy.append(make_case("wrong-wing-parent", "proxy_negative", CHARACTER, SKELETON,
                           date, profile, normalized/bad["file"], "--kind=skeletal-mesh",
                           exit_code=1, expected_failures=("skeleton_contract",)))
    for entry in proxy:
        actual = validator(blender, repo, out, entry, contract, "draft")
        assert actual["bones"] == 24
        if entry["category"] == "proxy_negative":
            data = read(Path(actual["report"]))
            verdict, = [check for check in data["checks"] if check["check"]=="skeleton_contract"]
            assert verdict["parent_mismatch"] == ["wing_upper.L"], verdict
        actual["expectationMet"] &= set(actual["warnings"]) == set(entry["requiredWarnings"])
        records[entry["name"]] = {**actual, "report": Path(actual["report"]).name}
        print(entry["name"], actual["status"], actual["fails"], actual["warnings"], flush=True)
    return records


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repo", required=True, type=Path)
    ap.add_argument("--blender", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    args = ap.parse_args()
    repo, out = args.repo.resolve(), args.out.resolve()
    if out.is_relative_to(repo):
        raise ValueError("Use an output directory outside the checkout.")
    out.mkdir(parents=True, exist_ok=False)
    control = runpy.run_path(str(repo/REGRESSION))
    baseline = repo/BASELINE
    guard = sha(baseline)
    roundtrip = out/"roundtrip"
    export_script = Path(__file__).with_name("export-proxy.py")
    code = control["blender"](args.blender, repo, export_script,
                              ["--repo", repo, "--out", roundtrip], out/"export.log")
    if code:
        raise RuntimeError(f"Jabberwock export exited {code}; see export.log.")
    assert SKELETON not in read(baseline)["skeletons"]
    base = read(control["overlay"](repo, out))
    proposed_family = read(roundtrip/"family.json")
    base["skeletons"][SKELETON] = proposed_family
    base["revision"] = "winged-quadruped-proxy-regression-2026-11-28"
    contract = out/"overlay-with-jabberwock.json"
    write(contract, base)
    result = {"schema":"unmatched.jabberwock-proxy-contract-regression/1",
              "scope":"Technical verification on a weighted proxy; no production approval or registration.",
              "productionEligible":False,"productionContractSha256":guard,"overlaySha256":sha(contract),
              "validatorSha256":sha(repo/VALIDATOR),"exportReceipt":read(roundtrip/"export-readback.json"),
              "proxy":{},"controls":[]}
    controls = out/"controls"
    controls.mkdir(exist_ok=True)
    result["proxy"] = verify(repo, out, args.blender, control, roundtrip, contract)
    pilot_exports, code = control["export_pilots"](args.blender, repo, controls)
    if code:
        raise RuntimeError(f"Stock creature normalization exited {code}; see controls/export.log.")
    for entry in control["cases"](repo, pilot_exports, baseline):
        overlay = control["validate"](args.blender, repo, controls, entry, contract, "proposed")
        current = None if entry["category"] == "new_pilot" else control["validate"](
            args.blender, repo, controls, entry, baseline, "current")
        same = True
        if current:
            first, second = (read(Path(row["report"])) for row in (current, overlay))
            same = (current["exit"] == overlay["exit"] and
                    {k for k in first.keys() | second.keys() if first.get(k) != second.get(k)}
                    <= {"contract", "contract_revision"})
        condensed = {k: v for k, v in overlay.items() if k not in {"report","expectationMet"}}
        result["controls"].append({"name":entry["name"],**condensed,"sameAsCurrent":same if current else None,
                                   "expected":overlay["expectationMet"] and (not current or current["expectationMet"]) and same})
        print(entry["name"], overlay["status"], condensed["fails"], same, flush=True)
    passed = all(row["expectationMet"] for row in result["proxy"].values()) and all(row["expected"] for row in result["controls"])
    result["result"] = "pass" if passed and sha(baseline) == guard else "fail"
    write(out/"verification.json", result)
    return result["result"] != "pass"


if __name__ == "__main__":
    sys.exit(main())
