#!/usr/bin/env python3
"""Cross-repository contract gate CLI (AUD-ARC-07).

Runs the repo-wide data & contract checks in one reproducible command:
  1. pytest on test_registry_writer.py + test_hud_contract.py + test_protocol_version.py
  2. tools/tripo-pipeline/validate_registry.py --json
  3. tools/art/registration_check.py --json
  4. tools/art/env_kit/layout_check.py --check-tray-all
  5. tools/art/check_sound_registry.py --json
  6. tools/s08/cue_contract/cue_contract.py validate-table
  7. hero-links.json -> asset-registry.json slug integrity

Usage:
  python tools/contract_gate.py [--json] [--strict]
Without --strict, known Track B asset gaps (missing legacy source3d GLBs in validate_registry,
incomplete registration_check figures) are reported as warnings while Track A invariants are enforced.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

_TOOLS_DIR = Path(__file__).resolve().parent
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))
from _common import load_json, repo_root  # noqa: E402

# Track B known external-asset exceptions (documented in 2026-12-01-project-audit-remediation-plan.md)
TRACK_B_REGISTRY_ERRORS = {
    "ASSET-MEDUSA-001.source3d[5]: missing repo:scraped-data/images/heroes/models/3eR7yPmdggV_bbHII_HIq.glb",
    "ASSET-KING-ARTHUR-001.source3d[1]: missing repo:scraped-data/images/heroes/models/xfdrwhmlwG_bbpcMBbfbv.glb",
}


def _run(cmd: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True, encoding="utf-8", errors="replace")


def check_hero_links(repo: Path) -> dict:
    hl = load_json(repo / "docs/art-pipeline/hero-links.json")
    reg = load_json(repo / "docs/art-pipeline/asset-registry.json")
    reg_slugs = {
        a["id"][len("ASSET-") : -len("-001")].lower()
        for a in reg.get("assets", [])
        if isinstance(a, dict) and str(a.get("id", "")).startswith("ASSET-") and str(a.get("id", "")).endswith("-001")
    }
    orphans = sorted(slug for slug in (hl.get("links") or {}) if slug not in reg_slugs)
    return {"ok": not orphans, "orphans": orphans, "totalLinks": len(hl.get("links") or {})}


def run_gate(repo: Path, *, strict: bool = False) -> dict:
    py = sys.executable
    results: dict[str, dict] = {}

    # 1. Core contract pytest suite
    pt = _run(
        [
            py,
            "-m",
            "pytest",
            "-p",
            "no:cacheprovider",
            "-q",
            "tools/art/tests/test_registry_writer.py",
            "tools/s08/hud_contract/test_hud_contract.py",
            "tools/s08/test_protocol_version.py",
            "tools/art/tests/test_check_sound_registry.py",
        ],
        repo,
    )
    results["pytest_contracts"] = {"ok": pt.returncode == 0, "rc": pt.returncode, "tail": (pt.stdout + pt.stderr)[-400:].strip()}

    # 2. validate_registry.py
    vr = _run([py, "tools/tripo-pipeline/validate_registry.py", "--json"], repo)
    try:
        vr_doc = json.loads(vr.stdout)
        all_errs = vr_doc.get("errors", [])
    except ValueError:
        all_errs = [vr.stderr.strip() or f"rc={vr.returncode}"]
    track_a_errs = [e for e in all_errs if e not in TRACK_B_REGISTRY_ERRORS]
    track_b_errs = [e for e in all_errs if e in TRACK_B_REGISTRY_ERRORS]
    results["validate_registry"] = {
        "ok": (not all_errs) if strict else (not track_a_errs),
        "trackA_errors": track_a_errs,
        "trackB_errors": track_b_errs,
    }

    # 3. layout_check --check-tray-all
    lc = _run([py, "tools/art/env_kit/layout_check.py", "--check-tray-all"], repo)
    results["layout_trays"] = {"ok": lc.returncode == 0, "rc": lc.returncode, "output": lc.stdout.strip()}

    # 4. cue_contract validate-table
    cc = _run([py, "tools/s08/cue_contract/cue_contract.py", "validate-table"], repo)
    results["cue_contract"] = {"ok": cc.returncode == 0, "rc": cc.returncode, "output": cc.stdout.strip()}

    # 5. hero-links -> asset-registry
    results["hero_links"] = check_hero_links(repo)

    # 6. check_sound_registry
    sr = _run([py, "tools/art/check_sound_registry.py", "--json"], repo)
    try:
        sr_doc = json.loads(sr.stdout)
    except ValueError:
        sr_doc = {"ok": False, "error": sr.stderr.strip() or f"rc={sr.returncode}"}
    results["sound_registry"] = {
        "ok": bool(sr_doc.get("ok")) if strict else (sr_doc.get("counts", {}).get("missingBankUassets", 0) == 0),
        "counts": sr_doc.get("counts", {}),
        "strict_ok": bool(sr_doc.get("ok")),
    }

    # 7. registration_check (summary only unless --strict)
    rc_proc = _run([py, "tools/art/registration_check.py", "--json"], repo)
    try:
        rc_doc = json.loads(rc_proc.stdout)
        summary = rc_doc.get("summary", {})
    except ValueError:
        summary = {"error": rc_proc.stderr.strip() or f"rc={rc_proc.returncode}"}
    results["registration_check"] = {
        "ok": (rc_proc.returncode == 0) if strict else ("error" not in summary),
        "strict_ok": rc_proc.returncode == 0,
        "summary": summary,
    }

    overall_ok = all(v["ok"] for v in results.values())
    return {"ok": overall_ok, "strict": strict, "checks": results}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repo", type=Path, default=repo_root(Path(__file__)))
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    report = run_gate(args.repo, strict=args.strict)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        for name, info in report["checks"].items():
            print(f"[{'PASS' if info['ok'] else 'FAIL'}] {name}")
        print(f"CONTRACT_GATE: {'PASS' if report['ok'] else 'FAIL'} (strict={report['strict']})")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
