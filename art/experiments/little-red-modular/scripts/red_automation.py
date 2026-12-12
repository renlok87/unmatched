"""Condense the actual UE automation results. Reject partial passes and empty runs."""

from __future__ import annotations

from red_output import write_text
import argparse
import csv
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parents[2]
WORK = ROOT / "work"
sys.path.insert(0, str(REPO / "tools/art"))
import check_sound_registry as registry  # noqa: E402
from red_design import MESH, SKINS  # noqa: E402

TESTS = {
    "Unmatched.S08.Audio.LittleRed",
    "Unmatched.S08.Audio.LittleRedCards",
    "Unmatched.S08.Modular.LittleRed",
}
MODULE = "Unmatched.S08.Modular.LittleRed"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def automate(folder, expected=None, arc=23):
    report = folder / "report/index.json"
    data = json.loads(report.read_text(encoding="utf-8-sig"))
    tests = {v["fullTestPath"]: v for v in data["tests"]}
    if any(data[k] for k in ("failed", "notRun", "inProcess")) or len(tests) != len(data["tests"]):
        raise ValueError(f"Incomplete automation suite in {folder}")
    if expected and tests.keys() != expected:
        raise ValueError(tests.keys())
    if not expected and (len(tests) < 50 or not TESTS.issubset(tests)):
        raise ValueError("Regression did not include both dedicated tests or was too short")
    if len(tests) != data["succeeded"] + data["succeededWithWarnings"]:
        raise ValueError("UE result count mismatch")
    warnings = {}
    for name, test in tests.items():
        if test["state"] != "Success" or test["errors"]:
            raise ValueError(name)
        if test["warnings"]:
            warnings[name] = test["warnings"]
        if name in TESTS and test["warnings"]:
            raise ValueError(f"Unexpected warnings for {name}")
    triangles = {}
    components = {}
    apron = None
    clips = {}
    pulse = None
    travel = None
    for e in tests[MODULE]["entries"]:
        message = e["event"]["message"]
        section = re.fullmatch(r"LittleRed skin=(\w+) mesh=(\w+) triangles=(\d+)", message)
        if section:
            entries = components.setdefault(section[1], {})
            if section[2] in entries:
                raise ValueError(message)
            entries[section[2]] = int(section[3])
        cloth = re.fullmatch(r"LittleRed apron samples=(\d+) panel=(\d+) ribbon=(\d+)", message)
        if cloth:
            apron = dict(samples=int(cloth[1]), panel=int(cloth[2]), ribbon=int(cloth[3]))
        tri = re.fullmatch(r"LittleRed skin=(\w+) triangles=(\d+) base=(\d+)", message)
        if tri:
            if int(tri[3]) != 1440 or not 1 <= int(tri[2]) <= 750000 or tri[1] in triangles:
                raise ValueError(message)
            triangles[tri[1]] = int(tri[2])
        m = re.fullmatch(
            r"LittleRed (\w+) samples=(\d+) sole_mm=([\d.]+) radius_cm=([\d.]+) socket_uu=([\d.]+)", message
        )
        if m:
            clips[m[1]] = dict(
                samples=int(m[2]), sole_mm=float(m[3]), radius_cm=float(m[4]), socket_uu=float(m[5])
            )
        move = re.fullmatch(r"LittleRed travel samples=(\d+) min_mm=([-\d.]+) max_mm=([-\d.]+)", message)
        if move:
            travel = dict(samples=int(move[1]), min_mm=float(move[2]), max_mm=float(move[3]))
        if message.startswith("LittleRed contact arc samples="):
            pulse = int(message.split("=")[1])
    if len(clips) != 7 or sum(v["samples"] for v in clips.values()) != 839 or arc != pulse:
        raise ValueError(("Missing measurements", clips, pulse, arc))
    if not travel or travel["samples"] != 112 or not -0.10 <= travel["min_mm"] <= travel["max_mm"] <= 0.10:
        raise ValueError(("Invalid moving support", travel))
    sweep = json.loads((WORK / "interframe_qa.json").read_bytes())
    blend = json.loads((WORK / "blend_qa_audit.json").read_bytes())
    source_counts = blend["triangles_by_skin"]
    expected_components = {
        skin["id"]: {
            key: blend["meshes"][mesh]["tris"]
            for key, mesh in MESH.items()
            if key not in skin["hiddenParts"] + skin["hiddenProps"]
        }
        for skin in SKINS
    }
    if triangles != source_counts or components != expected_components:
        raise ValueError(("Unexpected imported topology", components, expected_components))
    if apron != {"samples": 839, "panel": 8096, "ribbon": 2736}:
        raise ValueError(("Incomplete cloth readback", apron))
    for clip, result in clips.items():
        source = sweep["clips"]["WalkCycle" if clip == "Walk" else clip]
        if (
            result["samples"] != source["samples"]
            or abs(result["radius_cm"] - source["max_contact_radius_cm"]) > 0.02
            or result["radius_cm"] > 50
            or result["sole_mm"] > 0.10
            or result["socket_uu"] != 0
        ):
            raise ValueError((clip, result))
    return {
        "passed": len(tests),
        "failed": data["failed"],
        "not_run": data["notRun"],
        "warnings": warnings,
        "report_sha256": sha(report),
        "suite": sorted(tests),
        "clips": clips,
        "render_triangles": triangles,
        "mesh_triangles": components,
        "apron_clear": apron,
        "travel": travel,
        "visible_arc_samples": pulse,
    }


def existing_sounds():
    """Exact game paths for Red's original voice, stings and the shared dissolve cue."""
    src = REPO / "unreal/Unmatched/Source/Unmatched/S08"
    banks = registry.parse_audio_bank(registry.discover_bank_inls(src))
    groups = {
        "voice": sorted(
            {v for k, values in banks.items() if k.startswith("VO-LITTLERED-") for v in values}
        ),
        "stings": sorted(
            {
                v
                for action in ("SELECT", "WIN", "LOSE", "SIDEKICK-DOWN")
                for v in banks[f"STG-{action}-LITTLERED"]
            }
        ),
        "shared_dissolve": sorted(set(banks["DTH-DISSOLVE"])),
    }
    if {k: len(v) for k, v in groups.items()} != {"voice": 75, "stings": 4, "shared_dissolve": 2}:
        raise ValueError("Missing voice, result/selection sting or dissolve take")
    return groups


def sound_registry():
    src = REPO / "unreal/Unmatched/Source/Unmatched/S08"
    all_files = registry.discover_bank_inls(src)
    private = src / "S08LittleRedAudioBankData.inl"
    if all_files.count(private) != 1:
        raise ValueError("Incorrect Foley include count")
    local = registry.parse_audio_bank(private)
    manifest = json.loads((WORK / "foley.json").read_bytes())
    expected = {
        k: [manifest["ue_dest"] + "/" + take["name"] for take in v] for k, v in manifest["banks"].items()
    }
    if local != expected or len(local) != 13 or sum(map(len, local.values())) != 33:
        raise ValueError("Incorrect Foley sample table")
    txt = "\n".join(p.read_text(encoding="utf-8-sig") for p in all_files)
    ids = [m[1] for m in registry.BANK_RE.finditer(txt)]
    with (REPO / "docs/game-design/audio/03-sound-registry.csv").open(
        encoding="utf-8-sig", newline=""
    ) as stream:
        rows = list(csv.DictReader(stream))
    for key in local:
        matches = [r for r in rows if r["id"] == key]
        if len(matches) != 1 or ids.count(key) != 1 or matches[0]["status"] != "in-game":
            raise ValueError(f"Missing or ambiguous sound ID {key}")
        if not matches[0]["file"].startswith(manifest["ue_dest"] + "/"):
            raise ValueError("Unscoped CSV path")
    full = registry.check_sound_registry(REPO)
    errors = [s for k, v in full.items() if isinstance(v, list) for s in v if "LITTLERED" in s.upper()]
    if errors:
        raise ValueError(errors)
    return {
        "hero_errors": errors,
        "local_banks": {k: len(v) for k, v in local.items()},
        "csv_rows_verified": len(local),
        "global_status": "PASS" if full["ok"] else "FAIL",
        "global_counts": full["counts"],
        "missing_ids_sha256": hashlib.sha256("\n".join(full["missingInCsv"]).encode()).hexdigest(),
    }


def main():
    ap = argparse.ArgumentParser()
    for k in ("focus", "reduced", "regression"):
        ap.add_argument(k, type=Path, help="Run folder created by review.ps1")
    args = ap.parse_args()
    runs = {
        "focus": automate(args.focus, TESTS),
        "reduced_motion": automate(args.reduced, {MODULE}, arc=0),
        "regression": automate(args.regression),
    }
    ref = runs["focus"]["clips"]
    if not all(v["clips"] == ref and v["travel"] == runs["focus"]["travel"] for v in runs.values()):
        raise ValueError("Deformation changed between runs")
    proof = {
        "status": "PASS",
        "scope": "Little Red and the selected regression suites",
        "runtime": "UnmatchedEditor Win64 Development, NullRHI, CPU skinning",
        "contact_source": "US08ContactAnimNotify",
        "contact_ms": 292,
        "sample_hz": 96,
        "samples_per_run": sum(c["samples"] for c in ref.values()),
        "maximum_sole_error_mm": max(c["sole_mm"] for c in ref.values()),
        "maximum_socket_error_uu": max(c["socket_uu"] for c in ref.values()),
        "maximum_radius_cm": max(c["radius_cm"] for c in ref.values()),
        "interframe_sha256": sha(WORK / "interframe_qa.json"),
        "registry": sound_registry(),
        "runs": runs,
    }
    write_text(
        (WORK / "automation_qa.json"), json.dumps(proof, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    print("Reviewed", len(runs["regression"]["suite"]), "distinct UE tests and two focused runs")
    print("Maximum sole error (mm)", proof["maximum_sole_error_mm"])


if __name__ == "__main__":
    main()
