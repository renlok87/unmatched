#!/usr/bin/env python3
"""W5b-R «Исправление читаемости доски»: live re-shoot on three boards and the re-measurement by the methods
registered BEFORE the shots in <evidence>/t53-thresholds.json (rings rev 2 + rev 1, shape classifier, zones rev 2,
tags / damage rev 2, icon rev 3, K3 panel rule, SHOT captured).

    python tools/art/t53_readability.py k1       --board <key> --evidence <dir> --build-record .. --package-record ..
                                                  [--probe 24|48]
    python tools/art/t53_readability.py k3       --board <key> --evidence <dir> --build-record .. --package-record ..
    python tools/art/t53_readability.py analyze  --board <key> --evidence <dir> --k1-run .. --k3-run ..
                                                  --probe24-run .. --probe48-run .. [--derived-root ..]
    python tools/art/t53_readability.py sheets   --evidence <dir>
    python tools/art/t53_readability.py table    --evidence <dir> [--t52 <T5.2 evidence dir>]

k1 / k3 wrap tools/art/art004_live_k2.py run (run-phase2-demo) and tools/art/t52_art3_live.py k3 (run-combat-demo)
with -RequireRenderReference and -RequireShotCaptured; the clients run offscreen at -ClientFps 30 (the T5.2 method).
Statuses stay honest: «измерено», never «принято»; the art verdict is the agent's self-review.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
for _p in (str(_HERE), str(_HERE / "qa010")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from t53_lib import (  # noqa: E402, F401
    BOARDS,
    CELL,
    COMBAT_MARKER,
    CONCURRENT,
    FIGHTER_NAMES,
    GLYPH_SLOT,
    HERE,
    L,
    PERF_STATUS,
    PLATE_LINE,
    PROFILES,
    QA010,
    REPO,
    RING,
    SHAPE_V2,
    T52,
    T52_EVIDENCE,
    TEAM_RING,
    TOKEN_DIR,
    TOKEN_DIR_V3,
    TOKENS,
    Shot,
    _bbox,
    _cmd_analyze,
    _cmd_rings_rev3,
    _context_tiles,
    _crop,
    _rng,
    _trace_for,
    _vr,
    analysis_thresholds,
    band_samples,
    block_tag_binding,
    chip_vs_ring,
    classify_shape,
    classify_shape_v2,
    cmd_analyze,
    cmd_k1,
    cmd_k3,
    cmd_rings_rev3,
    cmd_sheets,
    cmd_table,
    diag_range,
    evidence_ring_bands,
    fighter_scale,
    fit_shape,
    icon_binding,
    in_sector,
    inter_area,
    k3_panels,
    lab_of,
    load_json,
    plate_bound,
    plate_line_before,
    plate_state,
    plate_vs_figures,
    point_rect_dist,
    project_many,
    ray_centerline,
    rect_area,
    rect_gap,
    rim_bound_uu,
    rim_of,
    ring_bands,
    ring_tile_reference_rev3,
    rings_rev2,
    rings_rev3,
    run_qa,
    shape_in_variants,
    slot_points,
    tag_binding_scan,
    tags_damage,
    text_contrast,
    threshold_revision,
    thresholds,
    token_textures,
    umg_rects,
    variant_mask,
    variant_masks,
    wcag,
    write_checklist,
    zone_pairs_by_shape,
    zones_rev2,
)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("k1", "k3"):
        s = sub.add_parser(name)
        s.add_argument("--board", required=True, choices=sorted(BOARDS))
        s.add_argument("--evidence", required=True)
        s.add_argument("--work", default=r"C:\tmp\w5br\runs")
        s.add_argument("--build-record", required=True)
        s.add_argument("--package-record", required=True)
        if name == "k1":
            s.add_argument("--probe", choices=["24", "48"])
    an = sub.add_parser("analyze")
    an.add_argument("--board", required=True, choices=sorted(BOARDS))
    an.add_argument("--evidence", required=True)
    an.add_argument("--k1-run", required=True)
    an.add_argument("--k3-run", required=True)
    an.add_argument("--probe24-run")
    an.add_argument("--probe48-run")
    an.add_argument("--derived-root", default=r"C:\tmp\w5br\derived")
    sh = sub.add_parser("sheets")
    sh.add_argument("--evidence", required=True)
    tb = sub.add_parser("table")
    tb.add_argument("--evidence", required=True)
    tb.add_argument("--t52")
    r3 = sub.add_parser("rings-rev3")
    r3.add_argument("--board", required=True, choices=sorted(BOARDS))
    r3.add_argument("--evidence", required=True)
    r3.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    return {"k1": cmd_k1, "k3": cmd_k3, "analyze": cmd_analyze, "sheets": cmd_sheets, "table": cmd_table,
            "rings-rev3": cmd_rings_rev3}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
