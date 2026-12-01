#!/usr/bin/env python3
"""ART-004 live packaged K2 harness (stage 3, T1.1): build, package, run, record.

Runs in the art worktree (the only checkout with the v2/v3 candidate .uasset
files). Every step writes a JSON record next to its evidence so the frame
classifier (tools/art/classify_evidence.py, grade "strict") can prove provenance.

  build    Build.bat Unmatched Win64 Development (hidden). Result from the
           UTF-16 log via Select-String 'Result: (Succeeded|Failed)' (Build.bat
           may exit 0 on a compile error), WITH_LIVE_CODING of every game-target
           SharedDefinitions.*.h, sha256 of Binaries/Win64/Unmatched.exe.
  package  tools/s08/package-client.ps1 -SkipBuild (its guard refuses a
           -NoLiveCoding game target). --direct runs the same BuildCookRun
           -skipbuild WITHOUT that guard and exists only for the WITH_RELOAD
           A/B experiment. Checks the candidate names in DevelopmentAssetRegistry
           .bin and sha256(staged inner exe) == sha256(Binaries exe); the staged
           ROOT Unmatched.exe is a launcher stub and never matches.
  run      One tools/s08/run-phase2-demo.ps1 pair (host + joiner, -ClientFps,
           -ClientPerf). Demo accounts come from backend/.env into the child
           environment only (never argv). Samples nvidia-smi (GPU total and
           per-process pmon) during the run, copies the packaged client logs
           Unmatched*.log right after the run (the next package step wipes the
           stage dir), writes perf.json, timing.json, a sidecar
           <frame>.evidence.json per PNG and extends manifest.json.
  baseline nvidia-smi sample with no client running (reference for the pair).
  metrics  K2 crop metrics around the traced Head-socket projection
           (thresholds.json E1_k2_live K2-01..K2-05) for a set of run dirs.
           --threshold-set registered (default, T1.1 behaviour, host frames):
           K2-02/K2-03 on the registered fallback bands are reported as
           formally computed but "не измерено (невалидно)": the bands miss the
           face and the crown on screen (FALLBACK_BAND_AUDIT); band overlays
           k2-bands-*.png are written for the placement check.
           --threshold-set rev1-t23 (thresholds.json revisions[], T2.3,
           «предложено»): crop around proj(Head+12 uu), side 3 x proj(Head..
           Head+24 uu); face / crown / neck see-through masks are the Blender
           ID renders of the SAME variant (selected by the traced mesh)
           reprojected into the frame through the traced camera; host and
           joiner frames; K2-02..K2-04 count only after a placement review of
           the k2-bands-rev1-t23-*.png overlays (--placement-review).
  perf02   PERF-02 p95 frame time against a threshold set (perf-summary.json).

Statuses stay honest: a passing run is "измерено" (measured), never
"художественно принято" (artistically accepted).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from art004_lib import (  # noqa: E402, F401
    API,
    ART_BOARDS,
    ASSET_REGISTRY,
    BACKEND_ENV,
    BAND_STATUS_INVALID,
    BIN_EXE,
    CAM_FIGHTER_TOL_PX,
    CAM_RESIDUAL_TOL_PX,
    CAM_SHIFT_TOL_UU,
    CLASS_ID,
    DARK_DILATE,
    DARK_LUMA,
    DEFAULT_GUS,
    DEMO,
    FALLBACK_BAND_AUDIT,
    FIGURE_IDS,
    GAME_DEFS,
    GAP_ID,
    ID_CLASSES,
    MESH,
    NO_WINDOW,
    OBSERVED_HEAD_ZONE_Z,
    PACKAGE,
    PROJECT_DIR,
    PROPOSED_THRESHOLD_REVISION,
    RAW_ROOT,
    REPO,
    REV_MEASURED,
    REV_PENDING,
    REV_PLACEMENT_FAILED,
    REV_SMALL,
    REVIEW_BOARD_ID,
    SHOT_KV,
    SIDECAR_SCHEMA,
    SOCKET_TOL_UU,
    STAGE_ROOT,
    STAGED_CSV,
    STAGED_GUS,
    STAGED_INNER_EXE,
    STAGED_LOGS,
    STAGED_ROOT_EXE,
    THRESHOLD_SET_REGISTERED,
    THRESHOLD_SET_REV1,
    THRESHOLDS_JSON,
    TRACE_TS,
    UE_BOARD_HFOV_DEG,
    UE_BOARD_ROT,
    UE_ROOT,
    UPROJECT,
    PinholeCamera,
    Samplers,
    _dig,
    _k2_masks,
    _mean,
    _outline,
    _vec,
    _zoom_tag,
    blender_camera_in_world,
    blender_m_to_ue_local,
    cmd_baseline,
    cmd_build,
    cmd_csvsummary,
    cmd_metrics,
    cmd_metrics_revision,
    cmd_package,
    cmd_perf02,
    cmd_perfsummary,
    cmd_run,
    fighter_dir_to_world,
    fighter_to_world,
    find_client_pids,
    free_virtual_gb,
    full_depth,
    id_label_image,
    ini_value,
    junction_gap_mask,
    k2_revision_values,
    listeners,
    live_to_blender,
    load_backend_env,
    load_json,
    load_mask_source,
    load_placement_review,
    load_threshold_set,
    now_local,
    parse_gpu_csv,
    parse_perf,
    parse_pmon,
    parse_shot,
    parse_timing,
    perf02_evaluate,
    placement_verdict,
    plane_mapping_error,
    process_info,
    ps,
    ps_quote,
    registered_art_board,
    rel,
    reproject_labels,
    revision_frame,
    rgba_pixels_sha256,
    select_string,
    sha256_file,
    shared_definitions,
    silhouette_registration,
    stats,
    summarize_csv,
    trace_time,
    ue_camera_from_trace,
    write_csv_summary,
    write_json,
    write_revision_overlay,
)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--label", required=True)
    b.add_argument("--out", required=True)
    b.add_argument("--max-parallel", type=int, default=0)
    b.add_argument("--extra", action="append", default=[],
                   help="one extra UBT flag per occurrence: --extra=-NoLiveCoding --extra=-MapFile")
    p = sub.add_parser("package")
    p.add_argument("--label", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--direct", action="store_true", help="A/B only: BuildCookRun -skipbuild without the guard")
    p.add_argument("--expect-refusal", action="store_true")
    r = sub.add_parser("run")
    r.add_argument("--label", required=True)
    r.add_argument("--evidence-dir", required=True)
    r.add_argument("--work", default=r"C:\tmp\t11\runs")
    r.add_argument("--board-id", default=REVIEW_BOARD_ID)
    r.add_argument("--variant", choices=["none", "face-neck-v2", "head-tilt-v3"], default="none")
    r.add_argument("--zoom", type=float, default=0.0)
    r.add_argument("--shot-after", type=int, default=36)
    r.add_argument("--run-seconds", type=int, default=50)
    r.add_argument("--client-fps", type=int, default=30)
    r.add_argument("--csv-frames", type=int, default=1200)
    r.add_argument("--build-record")
    r.add_argument("--package-record")
    r.add_argument("--expect-crash", action="store_true")
    r.add_argument("--demo-arg", action="append", default=[],
                   help="extra run-phase2-demo.ps1 token per occurrence (use --demo-arg=-Flag)")
    r.add_argument("--perf-status", help="status of perf.json / perf-csv.json (W5b-R: the H2 background label)")
    r.add_argument("--concurrent-gpu-users", help="free-text note of other GPU users during the run")
    g = sub.add_parser("baseline")
    g.add_argument("--out", required=True)
    g.add_argument("--seconds", type=int, default=20)
    cs = sub.add_parser("csvsummary", help="(re)write perf-csv.json for run dirs and list it in manifest.json")
    cs.add_argument("run_dirs", nargs="+")
    ps_ = sub.add_parser("perfsummary")
    ps_.add_argument("--out", required=True)
    ps_.add_argument("--baseline")
    ps_.add_argument("run_dirs", nargs="+")
    mm = sub.add_parser("metrics")
    mm.add_argument("--out", required=True)
    mm.add_argument("--threshold-set", default=THRESHOLD_SET_REGISTERED,
                    help="'registered' (T1.1 bands, host frames) or a thresholds.json revisions[] id, e.g. "
                         f"{THRESHOLD_SET_REV1} (reprojected Blender ID masks)")
    mm.add_argument("--thresholds", help="thresholds.json path (default: s3-baseline-2026-09-28)")
    mm.add_argument("--roles", help="revision sets only: client frames, default host,joiner")
    mm.add_argument("--placement-review", help="revision sets only: JSON review of the k2-bands-<set>-*.png overlays")
    mm.add_argument("--crops-dir", help="revision sets only: derived overlays / mask maps (default <out dir>/k2-crops-<set>)")
    mm.add_argument("run_dirs", nargs="+")
    pf = sub.add_parser("perf02", help="PERF-02 p95 per client of a perf-summary.json against a threshold set")
    pf.add_argument("--threshold-set", default=THRESHOLD_SET_REV1)
    pf.add_argument("--thresholds")
    pf.add_argument("--out")
    pf.add_argument("summary")
    a = ap.parse_args(argv)
    return {"build": cmd_build, "package": cmd_package, "run": cmd_run, "baseline": cmd_baseline,
            "metrics": cmd_metrics, "csvsummary": cmd_csvsummary,
            "perfsummary": cmd_perfsummary, "perf02": cmd_perf02}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
