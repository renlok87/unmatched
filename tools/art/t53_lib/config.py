"""Shared constants, geometry/colour utilities, and threshold loading for W5b-R / 5c-B readability tools."""
from __future__ import annotations

import math
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
_TOOLS_DIR = Path(__file__).resolve().parents[2]
for _p in (str(_TOOLS_DIR), str(HERE), str(HERE / "qa010")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from _common import load_json as _common_load_json, repo_root  # noqa: E402
import t52_art3_live as T52  # noqa: E402
import t53_team_ring as RING  # noqa: E402

L = T52.L
REPO = repo_root(Path(__file__))
QA010 = T52.QA010
PROFILES = T52.PROFILES
TOKENS = REPO / "docs" / "unreal" / "contracts" / "hud" / "hud-style-tokens.json"
TOKEN_DIR = REPO / "art" / "imagegen" / "mvp-v1" / "ui" / "actions" / "sized"
# IC-35 (VS-6 F1, ВР-IC15): the analysis measures the v3 token - sizes/action-attack-token[-glyphmask]-<n>.png of
# art/imagegen/hud-icons-v3 (24 / 32 / 48 and the other exports); the mvp-v1 pair only for a size v3 does not export
TOKEN_DIR_V3 = REPO / "art" / "imagegen" / "hud-icons-v3" / "sizes"
T52_EVIDENCE = REPO / "docs" / "game-design" / "evidence" / "ART-005" / "art3-live-3boards-2026-09-29"
BOARDS = T52.BOARDS
FIGHTER_NAMES = T52.FIGHTER_NAMES
TEAM_RING = re.compile(r"ARTPREVIEW team ring fighter=(\S+) team=(P[12]) look=(P[12]) mode=(\w+) shape=(\w+) shown=(\d)")
COMBAT_MARKER = re.compile(r"ARTPREVIEW combat marker fighter=(.+?) attacker=(\d) target=(\d)")
CELL = 100.0
PERF_STATUS = "измерено; ЗАГРЯЗНЕНО фоном H2 (headless Blender/Cycles параллельной линии героев) — не для ACC-022"
CONCURRENT = ("живой UnrealEditor PID 31756 (главный checkout, MCP :8123), Blender MCP :9876/:9877 и headless-процессы "
              "линии героев H2 работали параллельно; см. perProcessSmPct")


def token_textures(n: int) -> tuple[Path, Path]:
    """(glyph mask, token) of the target token at n px: v3 first, mvp-v1 as the fallback (IC-35)."""
    mask = TOKEN_DIR_V3 / f"action-attack-token-glyphmask-{n}.png"
    token = TOKEN_DIR_V3 / f"action-attack-token-{n}.png"
    if mask.is_file() and token.is_file():
        return mask, token
    return TOKEN_DIR / f"ui-action-attack-token-{n}-glyphmask.png", TOKEN_DIR / f"ui-action-attack-token-{n}.png"


def load_json(p: Path):
    return _common_load_json(Path(p))


def lab_of(rgb_u8):
    from qa010lib import color as C
    import numpy as np
    a = np.asarray(rgb_u8, dtype=np.uint8)
    return C.linear_to_lab(C.u8_to_linear(a))


def wcag(l1: float, l2: float) -> float:
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def rect_area(r) -> float:
    return max(0.0, r[2] - r[0]) * max(0.0, r[3] - r[1])


def inter_area(a, b) -> float:
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    return w * h if w > 0 and h > 0 else 0.0


def rect_gap(a, b) -> float:
    dx = max(b[0] - a[2], 0.0, a[0] - b[2])
    dy = max(b[1] - a[3], 0.0, a[1] - b[3])
    return math.hypot(dx, dy)


def point_rect_dist(p, r) -> float:
    dx = max(r[0] - p[0], 0.0, p[0] - r[2])
    dy = max(r[1] - p[1], 0.0, p[1] - r[3])
    return math.hypot(dx, dy)


def thresholds(evidence: Path) -> dict:
    """The registered thresholds of an evidence set: t5cb-thresholds.json (5c-B1 and later) or t53-thresholds.json
    (W5b-R)."""
    p = evidence / "t5cb-thresholds.json"
    return load_json(p if p.is_file() else evidence / "t53-thresholds.json")


def analysis_thresholds(evidence: Path) -> dict:
    """Thresholds as the analysis applies them. t53-thresholds.json (W5b-R): as registered. t5cb-thresholds.json
    (5c-B1+): its rule «всё, что ниже не переопределено, действует как в базе (с её ревизией 1)» - every top-level
    section is the base section updated by the 5c-B1 keys (shallow, per section), and `revisions` are the BASE
    revisions (revision 1 of the base = tag binding / plate-owner mode, which the 5c-B1 file inherits); the 5c-B1 own
    revisions (calibration of red / gray / rim, rim-bound window) are already folded into its sections and stay in
    `revisionsOwn`. Read-only: the registered files are not touched."""
    th = thresholds(evidence)
    base = th.get("base") or {}
    if not base.get("path"):
        return th
    bp = REPO / base["path"]
    bdoc = load_json(bp)
    merged = dict(bdoc)
    for k, v in th.items():
        if isinstance(v, dict) and isinstance(bdoc.get(k), dict):
            merged[k] = {**bdoc[k], **v}
        else:
            merged[k] = v
    merged["revisionsOwn"] = th.get("revisions") or []
    merged["revisions"] = [r for r in bdoc.get("revisions") or [] if r.get("revision") in (base.get("revisionsApplied") or [])]
    merged["_sources"] = {"thresholds": L.rel(evidence / "t5cb-thresholds.json"), "base": L.rel(bp)}
    return merged


def evidence_ring_bands(th: dict) -> dict:
    """Ring bands the frames of an evidence set were shot with: the registered geometry of a 5c-B1+ thresholds file
    (rings.geometry {'P1': {band: [r0, r1]}, 'P2': {...}}), else the W5b-R r3 bands (t53-thresholds.json keeps the
    geometry as text)."""
    g = (th.get("rings") or {}).get("geometry")
    if isinstance(g, dict) and isinstance(g.get("P1"), dict):
        return {s: {k: list(v) for k, v in g[lk].items() if isinstance(v, list)} for s, lk in (("p1", "P1"), ("p2", "P2"))}
    return RING.RING_BANDS_R3


def threshold_revision(th: dict, number: int) -> dict | None:
    """The registered revision `number` of t53-thresholds.json (None when not registered)."""
    return next((r for r in th.get("revisions") or [] if r.get("revision") == number), None)


def run_qa(args, json_out):
    return T52.qa(args, json_out)


__all__ = [
    "HERE",
    "T52",
    "RING",
    "L",
    "REPO",
    "QA010",
    "PROFILES",
    "TOKENS",
    "TOKEN_DIR",
    "TOKEN_DIR_V3",
    "T52_EVIDENCE",
    "BOARDS",
    "FIGHTER_NAMES",
    "TEAM_RING",
    "COMBAT_MARKER",
    "CELL",
    "PERF_STATUS",
    "CONCURRENT",
    "token_textures",
    "load_json",
    "lab_of",
    "wcag",
    "rect_area",
    "inter_area",
    "rect_gap",
    "point_rect_dist",
    "thresholds",
    "analysis_thresholds",
    "evidence_ring_bands",
    "threshold_revision",
    "run_qa",
]
