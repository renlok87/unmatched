"""Run a scratch-only parallel-contract FBX regression with one headless Blender at a time."""
import argparse
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

PILOTS = Path("art/pipeline-candidates")
RIG = Path("docs/art-pipeline/rig")
PROBE = RIG / "tabletop-creature-export-probe-2026-11-28"
CURRENT = RIG / "rig-contract.json"
VALIDATOR = Path("tools/tripo-pipeline/anim/validate_clip.py")
PRESET = Path("blender/_tools/presets/UM_FBX_v1.json")
HUMANOID = "UM_HUMANOID_17_v2"
LEGACY = "UM_HUMANOID_17_v1"
ANCHORED = "UM_ANCHORED_SPIRIT_10_v1"
QUADRUPED = "UM_TABLETOP_QUADRUPED_18_DRAFT_v1"
CONTROLS = {
    "Medusa": ("ASSET-MEDUSA-001", "20260929-h2-lookdev", "SK_Medusa_H2LD.fbx", "medusa-h2-lookdev/1"),
    "Arthur": ("ASSET-KING-ARTHUR-001", "20260929-h2-lookdev", "SK_KingArthur_H2LD.fbx", "king-arthur-h2-lookdev/1"),
    "Merlin": ("ASSET-MERLIN-001", "20260929-h2-lookdev", "SK_Merlin_H2LD.fbx", "merlin-h2-lookdev/1"),
    "Harpy": ("ASSET-HARPY-001", "20260929-h3-lookdev", "SK_Harpy_H3LD.fbx", "harpy-h3-lookdev/1"),
}
FIXTURE = Path("docs/art-pipeline/animation-library/fixtures/rig-contract-v2/AM_RigV2_LungeAttack_weaponL.fbx")
LEGACY_DIR = Path("blender/ASSET-MEDUSA-001/export")
ARCHER = PILOTS / "ASSET-YENNENGA-ARCHER-001"
PILOT_RECEIPTS = {
    "TheJackalope": PILOTS / "ASSET-THE-JACKALOPE-001/20261128-draft-hind-clearance/rig/rig-probe.json",
    "Kakodaemon": PILOTS / "ASSET-KAKODAEMON-001/20261128-draft-rig-probe/rig-probe.json",
}


def read(path):
    return json.loads(path.read_bytes())


def write(path, payload):
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def hash_file(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def matches_pin(path, expected, *, text_checkout=False):
    if not path.is_file():
        return False
    if hash_file(path) == expected:
        return True
    if not text_checkout:
        return False
    lf = path.read_bytes().replace(b"\r\n", b"\n")
    return any(hashlib.sha256(layout).hexdigest() == expected for layout in (lf, lf.replace(b"\n", b"\r\n")))


def describe(path, repo):
    path = path.resolve()
    return {"path": path.relative_to(repo).as_posix() if path.is_relative_to(repo) else path.as_posix(),
            "sha256": hash_file(path) if path.is_file() else None}


def blender(exe, repo, filename, extra, capture_path):
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUTF8": "1"}
    command = [str(exe), "-b", "--factory-startup", "-t", "4", "--python-exit-code", "2",
               "--python", str(filename), "--", *map(str, extra)]
    with capture_path.open("w", encoding="utf-8") as capture:
        return subprocess.run(command, cwd=repo, env=env, stdout=capture, stderr=subprocess.STDOUT,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), timeout=300).returncode


def overlay(repo, out):
    current = read(repo / CURRENT)
    draft = read(repo / PROBE / "candidate-contract.json")
    result = deepcopy(current)
    skeletons = result["skeletons"]
    skeletons[QUADRUPED] = deepcopy(draft["skeletons"][QUADRUPED])
    skeletons[QUADRUPED]["revision"] = "quadruped-draft-overlay-2026-11-28"
    # The shared anchored shape and fallback shoulder pair already match this pilot.
    extension = draft["skeletons"][ANCHORED]
    for field in ("bones", "armature_object", "strict_bones", "weapon"):
        assert skeletons[ANCHORED].get(field) == extension.get(field), field
    skeletons[ANCHORED]["characters"]["Kakodaemon"] = extension["characters"]["Kakodaemon"]
    result.update(schema="unmatched.rig-contract/3", revision="scratch-release-regression-2026-11-28",
                  status="scratch proposal; draft compatibility only; no production approval")
    path = out / "overlay-rig-contract.json"
    write(path, result)
    return path


def export_pilots(exe, repo, out):
    source = repo / PROBE / "export_probe.py"
    # Reuse the project's canonical normalization and export in full; change only which inputs it binds.
    text = source.read_text(encoding="utf-8")
    replacements = {
        '    "Wolf": "ASSET-WOLF-001",\n': "",
        '    draft = read_json(repository / asset_dir / "rig-probe.json")': (
            '    if character == "TheJackalope":\n'
            '        asset_dir = asset_dir.parent / "20261128-draft-hind-clearance" / "rig"\n'
            '    draft = read_json(repository / asset_dir / "rig-probe.json")'
        ),
    }
    for before, after in replacements.items():
        if text.count(before) != 1:
            raise RuntimeError(f"Upstream exporter changed at {before!r}")
        text = text.replace(before, after)
    exporter = out / "export_corrected_pilots.py"
    exporter.write_text(text, encoding="utf-8")
    (out / "candidate-contract.json").write_bytes((repo / PROBE / "candidate-contract.json").read_bytes())
    directory = out / "normalized"
    directory.mkdir(exist_ok=True)
    code = blender(exe, repo, exporter, ["--repo", repo, "--out", directory], out / "export.log")
    return directory, code


def case(name, category, character, skeleton, date, profile, file, *flags, exit_code=0,
         expected_failures=(), required_warnings=()):
    return {"name": name, "category": category, "character": character, "skeleton": skeleton,
            "artifactDate": date, "productionProfile": profile, "file": file, "flags": flags,
            "expectedExit": exit_code, "expectedFailures": list(expected_failures),
            "requiredWarnings": list(required_warnings)}


def cases(repo, normalized, baseline_contract):
    mesh = "--kind=skeletal-mesh"
    for character, skeleton in (("TheJackalope", QUADRUPED), ("Kakodaemon", ANCHORED)):
        yield case(character, "new_pilot", character, skeleton, "2026-11-28", "UM_FBX_v1 draft normalization",
                   normalized / f"SK_{character}_DraftExportProbe.fbx", mesh)
    for character, (asset, run, filename, profile) in CONTROLS.items():
        yield case(character, "existing_mesh", character, HUMANOID, "2026-09-29", profile,
                   repo / PILOTS / asset / run / "export" / filename, mesh)
    baseline_characters = read(baseline_contract)["skeletons"][HUMANOID]["characters"]
    if "YennengaArcher" in baseline_characters:
        yield case("YennengaArcher", "existing_mesh", "YennengaArcher", HUMANOID, "2026-11-28",
                   "Accepted shoulder repair H2", repo / ARCHER / "20261128-h2-shoulder-repair/export/SK_YennengaArcher_H2.fbx", mesh)
        yield case("YennengaArcher-NeutralHold-as-Idle", "expected_negative_control", "YennengaArcher", HUMANOID,
                   "2026-11-28", "Neutral tabletop hold presented as an authored Idle",
                   repo / ARCHER / "20261128-tabletop-idle/export/AM_YennengaArcher_Idle.fbx",
                   "--expect-duration=1.0", "--clip-role=idle", "--loop=true", exit_code=1,
                   expected_failures=("bones_move",), required_warnings=("visible_pose_change",))
    yield case("TheGenie", "existing_mesh", "TheGenie", ANCHORED, "2026-11-28", "UM_ANCHORED_SPIRIT_10_v1 cast rig probe",
               repo / PILOTS / "ASSET-THE-GENIE-001/20261128-cast-rig-probe/SK_TheGenie_TabletopMetalRigProbe.fbx", mesh)
    yield case("Medusa-v2-Lunge", "current_v2_clip_fixture", "Medusa", HUMANOID, "2026-09-29", "W4-D v2 fixture",
               repo / FIXTURE, "--expect-duration=0.5833")
    yield case("Medusa-legacy-Lunge", "grandfathered_v1_clip", None, LEGACY, "2026-09-28", "W4-D legacy allowlist",
               repo / LEGACY_DIR / "AM_Medusa_LungeAttack.fbx", "--expect-duration=0.5833",
               required_warnings=("skeleton_version", "armature_object_name"))
    yield case("Medusa-legacy-DeathSettle", "grandfathered_v1_clip", None, LEGACY, "2026-09-28",
               "W4-D legacy allowlist; terminal", repo / LEGACY_DIR / "AM_Medusa_DeathSettle.fbx",
               "--expect-duration=0.875", "--clip-role=terminal",
               required_warnings=("skeleton_version", "armature_object_name"))
    yield case("Medusa-legacy-Lunge-as-new-v2", "expected_negative_control", None, HUMANOID, "2026-09-28",
               "W4-D negative safeguard", repo / LEGACY_DIR / "AM_Medusa_LungeAttack.fbx", exit_code=1,
               expected_failures=("armature_object_name", "weapon_side", "ref_pose_facing"),
               required_warnings=("skeleton_contract", "ref_pose_root_axis"))


def validate(exe, repo, out, entry, contract, label):
    path = out / f"{entry['name']}-{label}.json"
    if path.is_file():
        path.unlink()
    src = entry["file"]
    if not src.is_file():
        return {"status": "missing_input", "expectationMet": False}
    args = [src, f"--contract={contract}", f"--skeleton={entry['skeleton']}", f"--out={path}", *entry["flags"]]
    if entry["character"] is not None:
        args.append(f"--character={entry['character']}")
    code = blender(exe, repo, repo / VALIDATOR, args, out / f"{entry['name']}-{label}.log")
    if not path.is_file():
        return {"status": "missing_report", "exit": code, "expectationMet": False}
    report = read(path)
    matches = (entry["expectedExit"] == code
               and sorted(entry["expectedFailures"]) == sorted(report["fails"])
               and set(entry["requiredWarnings"]).issubset(report["warnings"]))
    return {"status": report["result"], "exit": code, "fails": report["fails"], "warnings": report["warnings"],
            "bones": report["bone_count"], "skeletonRevision": report["contract_revision"],
            "sha256": report["clip_sha256"], "blender": report["blender"],
            "report": path.as_posix(), "expectationMet": matches}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--blender", type=Path, required=True)
    parser.add_argument("--pinned", type=Path, help="Archive folder with pinned baseline, overlay and checksums")
    parsed = parser.parse_args()
    repo, exe = parsed.repo.resolve(), parsed.blender.resolve()
    out = Path(__file__).resolve().parent
    if out.is_relative_to(repo):
        raise RuntimeError("Run only from scratch outside project")
    baseline_contract = repo / CURRENT
    if parsed.pinned:
        archive = parsed.pinned.resolve()
        pins = read(archive / "summary.json")
        baseline_contract = archive / pins["currentContract"]["archivePath"]
        contract = archive / pins["draftOverlay"]["archivePath"]
        for key, path in (("currentContract", baseline_contract), ("draftOverlay", contract),
                          *((key, repo / pins[key]["path"]) for key in
                            ("normalizationPreset", "validator", "sourceCandidate", "sourceExporter", "rules"))):
            if not matches_pin(path, pins[key]["sha256"], text_checkout=key not in ("currentContract", "draftOverlay")):
                raise RuntimeError(f"Pinned {key} missing or different: {path}")
        for entry in pins["cases"]:
            given = entry["input"]
            if given.get("generatedInScratch"):
                continue
            path = repo / given["path"]
            if not path.is_file() or hash_file(path) != given["sha256"]:
                raise RuntimeError(f"Pinned control {entry['name']} missing or different: {path}")
        for character, pilot in pins["pilotSources"].items():
            for key, recorded in pilot.items():
                path = repo / recorded["path"]
                if not matches_pin(path, recorded["sha256"], text_checkout=key == "receipt"):
                    raise RuntimeError(f"Pinned pilot {character} {key} missing or different: {path}")
    else:
        if "YennengaArcher" not in read(baseline_contract)["skeletons"][HUMANOID]["characters"]:
            raise RuntimeError("Current contract is missing the YennengaArcher regression control")
        contract = overlay(repo, out)
    pilot_sources = {}
    for character, relative in PILOT_RECEIPTS.items():
        receipt = repo / relative
        record = read(receipt)
        input_path = receipt.parent / (record["fbx"].get("path") or record["fbx"]["file"])
        input_fbx = describe(input_path, repo)
        input_glb = describe(repo / record["source"]["path"], repo)
        if input_fbx["sha256"] != record["fbx"]["sha256"] or input_glb["sha256"] != record["source"]["sha256"]:
            raise RuntimeError(f"{character} input missing or has unexpected hash: {input_fbx} / {input_glb}")
        pilot_sources[character] = {"fbx": input_fbx, "glb": input_glb, "receipt": describe(receipt, repo)}
    normalized, export_code = export_pilots(exe, repo, out)
    summary = {"schema": "unmatched.rig-v3-scratch-regression/1", "productionEligible": False,
               "currentContract": describe(baseline_contract, repo), "draftOverlay": describe(contract, repo),
               "normalizationPreset": describe(repo / PRESET, repo), "validator": describe(repo / VALIDATOR, repo),
               "pilotSources": pilot_sources, "normalizationExit": export_code,
               "normalizedReadback": describe(normalized / "roundtrip.json", repo), "status": "running", "cases": []}
    output = out / "summary.json"
    write(output, summary)
    print(f"Normalized pilot exports exit {export_code}", flush=True)
    generated = {case["name"]: case["input"]["sha256"] for case in pins["cases"]
                 if case["input"].get("generatedInScratch")} if parsed.pinned else {}
    for entry in cases(repo, normalized, baseline_contract):
        if entry["category"] == "new_pilot" and export_code != 0:
            result = {"status": "export_failed", "expectationMet": False}
        else:
            result = validate(exe, repo, out, entry, contract, "overlay")
        pin = generated.get(entry["name"])
        if pin is not None:
            result["pinnedNormalizedFbxSha256"] = pin
            result["normalizedFbxShaMatches"] = entry["file"].is_file() and hash_file(entry["file"]) == pin
            result["expectationMet"] &= result["normalizedFbxShaMatches"]
        baseline = None
        if entry["category"] != "new_pilot":
            baseline = validate(exe, repo, out, entry, baseline_contract, "current")
        difference = None
        unchanged = baseline is None
        if baseline and "report" in baseline and "report" in result:
            left, right = (read(Path(item["report"])) for item in (baseline, result))
            difference = sorted(key for key in left.keys() | right.keys() if left.get(key) != right.get(key))
            unchanged = baseline["exit"] == result["exit"] and set(difference) <= {"contract", "contract_revision"}
        merged = {key: value for key, value in entry.items() if key != "file"}
        merged.update(input=describe(entry["file"], repo), overlay=result, current=baseline, unchanged=unchanged, differingReportFields=difference,
                      expectationMet=result["expectationMet"] and (baseline is None or baseline["expectationMet"]) and unchanged)
        summary["cases"].append(merged)
        write(output, summary)
        print(entry["name"], result["status"], result.get("fails"), result.get("warnings"),
              "expected" if merged["expectationMet"] else "unexpected", flush=True)
    summary["status"] = "pass" if export_code == 0 and all(row["expectationMet"] for row in summary["cases"]) else "fail"
    write(output, summary)
    return 0 if summary["status"] == "pass" else 1


if __name__ == "__main__":
    sys.exit(main())
