#!/usr/bin/env python3
"""Update docs/art-pipeline/map-kits/<slug>/map.json gameplay.frames & gameplay.report for all 29 maps
from live UE 5.9 renders in docs/art-pipeline/evidence/all-29-maps-review-2026-12-05/iter-04/<slug>/.

Generates lightweight high-quality JPEG (q=90) siblings of bench-K1 / bench-K2x1p6 / bench-K2x2p5 PNGs
when missing so Art Hub serves crisp 1920x1080 live UE5 frames without bloating git with raw PNGs.

Usage:
  python -B tools/art/map_surface/update_all_29_map_json_frames.py --apply
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from PIL import Image

REPO = Path(__file__).resolve().parents[3]
MAP_KITS_DIR = REPO / "docs" / "art-pipeline" / "map-kits"
TOPO_DIR = REPO / "backend" / "prisma" / "fixtures" / "boards"
DEFAULT_EVIDENCE_REL = "docs/art-pipeline/evidence/all-29-maps-review-2026-12-05/iter-04"
DEFAULT_REPORT_REL = "docs/art-pipeline/evidence/all-29-maps-review-2026-12-05/README.md"

FRAME_ORDER = [
    "bench-K1-1920x1080",
    "bench-K2x1p6-1920x1080",
    "bench-K2x2p5-1920x1080",
]


def _load_topo_stats(slug: str) -> tuple[int, int, list[str]]:
    tp = TOPO_DIR / f"{slug}.topology.json"
    if not tp.is_file():
        return 0, 0, []
    t = json.loads(tp.read_text(encoding="utf-8"))
    spaces = t.get("spaces") or []
    edges = t.get("edges") or []
    starts = [s["id"] for s in spaces if s.get("start") is not None]
    if not starts:
        starts = [str(x) for x in (t.get("starts") or [])]
    return len(spaces), len(edges), starts


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--evidence-dir", default=DEFAULT_EVIDENCE_REL)
    ap.add_argument("--report", default=DEFAULT_REPORT_REL)
    ap.add_argument("--regen-jpg", action="store_true")
    a = ap.parse_args()

    ev_rel = a.evidence_dir.replace("\\", "/").strip("/")
    final_dir = REPO / ev_rel
    report_rel = a.report.replace("\\", "/").strip("/")

    metrics_path = final_dir / "metrics.json"
    metrics = json.loads(metrics_path.read_text(encoding="utf-8")).get("boards") or {} if metrics_path.is_file() else {}

    updated = 0
    missing: list[str] = []
    for map_dir in sorted(MAP_KITS_DIR.iterdir()):
        if not map_dir.is_dir():
            continue
        mj = map_dir / "map.json"
        if not mj.is_file():
            continue
        slug = map_dir.name
        bdir = final_dir / slug
        if not bdir.is_dir():
            missing.append(slug)
            continue

        frames_rel: list[str] = []
        for stem in FRAME_ORDER:
            png = bdir / f"{stem}.png"
            jpg = bdir / f"{stem}.jpg"
            if png.is_file():
                if a.apply and (a.regen_jpg or not jpg.is_file()):
                    Image.open(png).convert("RGB").save(jpg, quality=90, optimize=True)
                frames_rel.append(f"{ev_rel}/{slug}/{stem}.jpg")
            elif jpg.is_file():
                frames_rel.append(f"{ev_rel}/{slug}/{stem}.jpg")

        if not frames_rel:
            missing.append(slug)
            continue

        doc = json.loads(mj.read_text(encoding="utf-8"))
        gp: dict[str, Any] = doc.get("gameplay") if isinstance(doc.get("gameplay"), dict) else {}
        cells, edges, starts = _load_topo_stats(slug)
        if not gp.get("cells") and cells:
            gp["cells"] = cells
        if not gp.get("edges") and edges:
            gp["edges"] = edges
        if not gp.get("starts") and starts:
            gp["starts"] = starts

        bm = metrics.get(slug) or {}
        k1 = (bm.get("views") or {}).get("K1") or {}
        if not gp.get("summaryRu"):
            de_v = k1.get("minAdjZoneDE76")
            dl_v = k1.get("ringDL50")
            cl_v = k1.get("mapClipPct")
            jc_v = (bm.get("jaccard") or {}).get("maxJaccard")
            de_s = f"ΔE76={de_v:.1f}" if de_v is not None else ""
            dl_s = f"ΔL*={dl_v:.1f}" if dl_v is not None else ""
            cl_s = f"clip={cl_v:.2f}%" if cl_v is not None else ""
            jc_s = f"Jaccard={jc_v:.3f}" if jc_v is not None else ""
            stats_str = ", ".join(x for x in (de_s, dl_s, cl_s, jc_s) if x)
            gp["summaryRu"] = (
                f"Живой рендер UE 5.9 Win64 Development (DX12 SM6 High Lumen TSR 100%, 2026-12-05): "
                f"{gp.get('cells', cells)} клеток, {gp.get('edges', edges)} связей, уникальные PBR-ассеты CC0/Blender, "
                f"тематическая 4-слойная земля MI_EnvGround и 2-слойный атмосферный задник ({stats_str})."
            )

        gp["frames"] = frames_rel
        gp["report"] = report_rel
        doc["gameplay"] = gp

        if a.apply:
            mj.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        updated += 1

    print(json.dumps({"ok": len(missing) == 0, "updated": updated, "missing": missing}, indent=2))
    return 0 if not missing else 1


if __name__ == "__main__":
    raise SystemExit(main())
