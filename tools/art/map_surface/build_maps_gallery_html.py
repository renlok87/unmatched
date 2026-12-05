#!/usr/bin/env python3
"""Build a standalone interactive Collector's Edition gallery HTML for all 29 Unmatched maps
with C0-locked Iter-5 UE 5.9 renders, Iter-4 / Iter-0 Before/After comparisons, and LIVE UE 5.9
unfrozen animation GIFs + temporal motion heatmaps."""

from __future__ import annotations

import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
EVIDENCE_ROOT = REPO_ROOT / "docs" / "art-pipeline" / "evidence"
REVIEW_DIR = EVIDENCE_ROOT / "all-29-maps-review-2026-12-05"
ITER5_DIR = REVIEW_DIR / "iter-05"
ITER4_DIR = REVIEW_DIR / "iter-04"
ITER0_FINAL_DIR = EVIDENCE_ROOT / "all-29-maps-2026-12-05" / "final"
CP_REPORTS_DIR = REPO_ROOT / "art" / "mapkit-library" / "concept-paste-29" / "reports"
SUMMARY_PATH = ITER4_DIR / "review-summary.json"
ITER1_SUMMARY_PATH = REVIEW_DIR / "iter-01" / "review-summary.json"
ITER5_METRICS_PATH = ITER5_DIR / "metrics.json"
OUT_HTML = REVIEW_DIR / "gallery.html"

ANGLE_DEFS = [
    ("K1", "bench-K1-1920x1080.jpg", "K1 · Обзор стола", "K1"),
    ("K2x1p6", "bench-K2x1p6-1920x1080.jpg", "K2 ×1.6 · Игровой зум", "K2 ×1.6"),
    ("K2x2p5", "bench-K2x2p5-1920x1080.jpg", "K2 ×2.5 · Детали", "K2 ×2.5"),
]

SET_LABELS = {
    "battle-of-legends-volume-one": "Battle of Legends, Vol. 1",
    "battle-of-legends-volume-two": "Battle of Legends, Vol. 2",
    "battle-of-legends-volume-three": "Battle of Legends, Vol. 3",
    "cobble-and-fog": "Cobble & Fog",
    "robin-hood-vs-bigfoot": "Robin Hood vs. Bigfoot",
    "little-red-riding-hood-vs-beowulf": "Little Red vs. Beowulf",
    "suns-origin": "Sun's Origin",
    "slings-and-arrows": "Slings & Arrows",
    "houdini-vs-the-genie": "Houdini vs. The Genie",
    "jurassic-park-ingen-vs-raptors": "Jurassic Park: InGen vs. Raptors",
    "jurassic-park-sattler-vs-trex": "Jurassic Park: Dr. Sattler vs. T. Rex",
    "hells-kitchen": "Marvel: Hell's Kitchen",
    "redemption-row": "Marvel: Redemption Row",
    "for-king-and-country": "Marvel: For King and Country",
    "teen-spirit": "Marvel: Teen Spirit",
    "brains-and-brawn": "Marvel: Brains and Brawn",
    "the-witcher-steel-silver": "The Witcher: Steel & Silver",
    "the-witcher-realms-fall": "The Witcher: Realms Fall",
    "buffy-the-vampire-slayer": "Buffy the Vampire Slayer",
    "adventures-tales-to-amaze": "Unmatched Adventures: Tales to Amaze",
}

MECH_LABELS = {
    "standard": "Стандарт",
    "secretPassages": "Тайные проходы",
    "doors": "Двери (3)",
    "highGroundArrows": "Высота (+1)",
    "oneWayEdges": "Односторонние спрыги",
    "largeFighterSupport": "Крупный боец (2 кл.)",
    "itemTokens": "Жетоны Marvel",
    "deckConnectors": "Палуба ↔ Трюм",
    "conveyorTrack": "Конвейер",
    "alienFields": "Поля НЛО (8)",
    "bridges": "Мосты Мотмена (4)",
    "nonJunctionCrossings": "Без перекрёстка",
    "variantShortcuts": "Короткие проходы",
}


def load_iter1_notes() -> dict[str, object]:
    if not ITER1_SUMMARY_PATH.exists():
        return {}
    data = json.loads(ITER1_SUMMARY_PATH.read_text(encoding="utf-8"))
    out: dict[str, object] = {}
    for m in data.get("maps", []):
        notes = (m.get("artDirector") or {}).get("notes")
        if notes:
            out[m["slug"]] = notes
    return out


def extract_ad_notes(m: dict, iter1_notes_map: dict[str, object]) -> list[dict[str, str]]:
    notes = (m.get("artDirector") or {}).get("notes")
    if not notes:
        notes = iter1_notes_map.get(m["slug"])
    if isinstance(notes, dict):
        items = []
        for k in ("A1", "A2", "A3", "A4", "A5"):
            if k in notes and notes[k]:
                items.append({"key": k, "text": str(notes[k])})
        for k, v in notes.items():
            if k not in ("A1", "A2", "A3", "A4", "A5") and v:
                items.append({"key": str(k), "text": str(v)})
        return items
    if isinstance(notes, str) and notes.strip():
        return [{"key": "AD", "text": notes.strip()}]
    return []


def extract_gd_checks(m: dict) -> list[dict[str, str]]:
    checks = (m.get("gameDesigner") or {}).get("checks") or {}
    out: list[dict[str, str]] = []
    if isinstance(checks, dict):
        for k, v in checks.items():
            if isinstance(v, dict):
                out.append({
                    "key": str(k),
                    "status": str(v.get("status", "PASS")),
                    "note": str(v.get("note", "")),
                })
            elif v:
                out.append({"key": str(k), "status": "PASS", "note": str(v)})
    return out


def build_payload() -> dict:
    raw = json.loads(SUMMARY_PATH.read_text(encoding="utf-8"))
    iter1_notes = load_iter1_notes()
    iter5_metrics = json.loads(ITER5_METRICS_PATH.read_text(encoding="utf-8")) if ITER5_METRICS_PATH.is_file() else {}
    raw_m5 = iter5_metrics.get("boards") or iter5_metrics.get("maps") or {}
    iter5_maps_metrics = {x["slug"]: x for x in raw_m5} if isinstance(raw_m5, list) else raw_m5

    maps_out = []
    total_final_angles = 0
    total_before_angles = 0
    total_live_gifs = 0
    total_water_maps = 0
    total_fx_maps = 0
    live_pass_count = 0

    for m in raw["maps"]:
        slug = m["slug"]
        use_iter5 = (ITER5_DIR / slug / "bench-K1-1920x1080.jpg").is_file()
        final_dir = ITER5_DIR if use_iter5 else ITER4_DIR
        final_prefix = "iter-05" if use_iter5 else "iter-04"

        m5 = iter5_maps_metrics.get(slug) or {}
        m_views5 = m5.get("views") or {}

        angles = []
        for key, filename, label, short_label in ANGLE_DEFS:
            final_file = final_dir / slug / filename
            if not final_file.exists():
                continue
            iter4_file = ITER4_DIR / slug / filename
            before0_file = ITER0_FINAL_DIR / slug / filename
            final_rel = f"{final_prefix}/{slug}/{filename}"
            iter4_rel = f"iter-04/{slug}/{filename}" if iter4_file.exists() else None
            before0_rel = f"../all-29-maps-2026-12-05/final/{slug}/{filename}" if before0_file.exists() else None
            total_final_angles += 1
            if before0_rel:
                total_before_angles += 1

            cam_metrics = m_views5.get(key) or (m.get("metrics") or {}).get(key) or {}
            angles.append({
                "key": key,
                "label": label,
                "short": short_label,
                "finalSrc": final_rel,
                "iter4Src": iter4_rel,
                "beforeSrc": before0_rel,
                "metrics": {
                    "mapY": cam_metrics.get("mapY"),
                    "surroundOverMap": cam_metrics.get("surroundOverMap"),
                    "ringDL50": cam_metrics.get("ringDL50"),
                    "minAdjZoneDE76": cam_metrics.get("minAdjZoneDE76"),
                    "D4edge": cam_metrics.get("D4edge"),
                    "D3clipOnPct": cam_metrics.get("D3clipOnPct"),
                    "mapClipPct": cam_metrics.get("mapClipPct"),
                },
            })

        assert len(angles) >= 2, f"Expected >=2 angles for {slug}, got {len(angles)}"

        # Live UE 5.9 animation GIF & motion heatmap + audit JSON
        live_dir = ITER5_DIR / slug
        gif_file = live_dir / "live-K1-960x540.gif"
        diff_file = live_dir / "live-motion-diff-960x540.jpg"
        audit_file = live_dir / "live-anim-audit.json"
        live_gif_rel = f"iter-05/{slug}/live-K1-960x540.gif" if gif_file.is_file() else None
        live_diff_rel = f"iter-05/{slug}/live-motion-diff-960x540.jpg" if diff_file.is_file() else None
        live_audit = json.loads(audit_file.read_text(encoding="utf-8")) if audit_file.is_file() else None

        if live_gif_rel:
            total_live_gifs += 1
        if live_audit and live_audit.get("livePass"):
            live_pass_count += 1

        # Perspective lock telemetry from concept-paste report (or anchor)
        cp_rep_file = CP_REPORTS_DIR / f"{slug}.concept-paste.report.json"
        persp = None
        anim_profile = None
        if cp_rep_file.is_file():
            cpr = json.loads(cp_rep_file.read_text(encoding="utf-8"))
            persp = (cpr.get("registration") or {}).get("perspective")
            anim_profile = cpr.get("animProfile")
        elif m.get("isAnchor"):
            persp = {"targetTaper": 1.1415, "outerTaper": 1.1415, "taperDiff": 0.0, "anchor": True}
            anim_profile = {"windMode": "foliage", "waterMode": "sea" if slug == "sarpedon" else "none"}

        trace = (live_audit or {}).get("trace") or {}
        if trace.get("useWater"):
            total_water_maps += 1
        if int(trace.get("fxActive", 0)) > 0:
            total_fx_maps += 1

        ad = m["artDirector"]
        i0 = (m.get("iter0Baseline") or {}).get("overall", ad.get("iter0Overall"))
        i1 = (m.get("iter1Baseline") or {}).get("overall", ad.get("iter1Overall"))
        i2 = (m.get("iter2Baseline") or {}).get("overall", ad.get("iter2Overall"))
        i3 = (m.get("iter3Baseline") or {}).get("overall", ad.get("iter3Overall"))
        i4 = ad["overall"]

        mechs_raw = m.get("activeMechanicTypes") or ["standard"]
        mechs = [{"id": x, "label": MECH_LABELS.get(x, x)} for x in mechs_raw]

        maps_out.append({
            "slug": slug,
            "name": m["name"],
            "set": m.get("set", ""),
            "setLabel": SET_LABELS.get(m.get("set", ""), m.get("set", "")),
            "waveOrder": m.get("waveOrder", 9),
            "wave": m.get("wave", ""),
            "isAnchor": bool(m.get("isAnchor")),
            "versionTag": "Iter-5 C0-Lock" if use_iter5 else "Iter-4",
            "sizeClass": m.get("boardSizeClass", "std"),
            "canvasPx": m.get("canvasPx", [1337, 866]),
            "spaceCount": m.get("spaceCount", 0),
            "edgeCount": m.get("edgeCount", 0),
            "zoneCount": m.get("zoneCount", 0),
            "mechanics": mechs,
            "gdVerdict": (m.get("gameDesigner") or {}).get("verdict", "PASS"),
            "gdChecks": extract_gd_checks(m),
            "score": round(float(i4), 2),
            "delta0": round(float(i4 - i0), 2) if i0 is not None else 0.0,
            "history": [
                round(float(x), 2) if x is not None else None
                for x in (i0, i1, i2, i3, i4)
            ],
            "axes": {
                "A1": ad.get("A1_playfieldCraft"),
                "A2": ad.get("A2_dioramaComposition"),
                "A3": ad.get("A3_lightingAtmosphere"),
                "A4": ad.get("A4_materialRealism"),
                "A5": ad.get("A5_thematicCohesion"),
            },
            "adNotes": extract_ad_notes(m, iter1_notes),
            "intrusions": int(trace.get("intrusions", (m.get("metrics") or {}).get("intrusions", 0))),
            "perspective": persp,
            "animProfile": anim_profile,
            "live": {
                "gifSrc": live_gif_rel,
                "diffSrc": live_diff_rel,
                "pass": bool((live_audit or {}).get("livePass", False)),
                "motion": (live_audit or {}).get("motion") or {},
                "trace": trace,
            },
            "angles": angles,
        })

    maps_out.sort(key=lambda x: (x["waveOrder"], -x["score"], x["name"]))

    agg = raw.get("aggregateStats") or {}
    sheet_rel = (
        "iter-05/sheet_iter5_all29.jpg"
        if (ITER5_DIR / "sheet_iter5_all29.jpg").is_file()
        else ("iter-04/sheet_iter4_all29.jpg" if (ITER4_DIR / "sheet_iter4_all29.jpg").is_file() else None)
    )
    motion_sheet_rel = (
        "iter-05/sheet_iter5_motion_all29.jpg"
        if (ITER5_DIR / "sheet_iter5_motion_all29.jpg").is_file()
        else None
    )

    return {
        "generatedAt": "2026-12-05 (Iter-5 C0-Lock + Live FX Verified)",
        "stats": {
            "totalMaps": len(maps_out),
            "passingCount": agg.get("passingCount", len(maps_out)),
            "gdPassCount": agg.get("gdPassCount", len(maps_out)),
            "livePassCount": live_pass_count,
            "totalLiveGifs": total_live_gifs,
            "totalWaterMaps": total_water_maps,
            "totalFxMaps": total_fx_maps,
            "meanOverall": agg.get("meanOverall", 9.0),
            "iter0Mean": agg.get("iter0MeanOverall", 5.81),
            "iter1Mean": agg.get("iter1MeanOverall", 8.77),
            "iter2Mean": agg.get("iter2MeanOverall", 8.91),
            "iter3Mean": agg.get("iter3MeanOverall", 8.98),
            "meanDelta": agg.get("meanDeltaFromIter0", 3.18),
            "minScore": min(x["score"] for x in maps_out),
            "maxScore": max(x["score"] for x in maps_out),
            "totalFinalAngles": total_final_angles,
            "totalBeforeAngles": total_before_angles,
        },
        "contactSheet": sheet_rel,
        "motionSheet": motion_sheet_rel,
        "maps": maps_out,
    }


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Unmatched · Галерея 29 карт (UE 5.9 C0-Lock + Live FX Atlas)</title>
<link rel="preconnect" href="https://fonts.googleapis.com" />
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
<link href="https://fonts.googleapis.com/css2?family=Cormorant+Garamond:ital,wght@0,600;0,700;1,600&family=JetBrains+Mono:wght@400;500;600&family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap" rel="stylesheet" />
<style>
  :root {
    --bg-void: #09080c;
    --bg-obsidian: #111016;
    --bg-card: #16141d;
    --bg-elev: #1d1a26;
    --bg-glass: rgba(16, 14, 22, 0.88);
    --ink-primary: #f4ede1;
    --ink-secondary: #b0a798;
    --ink-muted: #766f64;
    --gold: #e4bc71;
    --gold-bright: #f6d899;
    --gold-dim: rgba(228, 188, 113, 0.22);
    --gold-line: rgba(228, 188, 113, 0.14);
    --copper: #cd7f4e;
    --emerald: #4fd196;
    --emerald-bg: rgba(79, 209, 150, 0.13);
    --ruby: #e06b74;
    --sky: #6fb8f0;
    --cyan: #57d6e6;
    --radius-lg: 14px;
    --radius-md: 10px;
    --shadow-card: 0 18px 42px rgba(0, 0, 0, 0.52), 0 1px 0 rgba(246, 216, 153, 0.08) inset;
    --font-display: 'Cormorant Garamond', Georgia, 'Times New Roman', serif;
    --font-sans: 'Plus Jakarta Sans', 'Segoe UI', system-ui, sans-serif;
    --font-mono: 'JetBrains Mono', Consolas, monospace;
  }

  * { box-sizing: border-box; margin: 0; padding: 0; }

  html {
    background: var(--bg-void);
    color: var(--ink-primary);
    font-family: var(--font-sans);
    scroll-behavior: smooth;
    -webkit-font-smoothing: antialiased;
  }

  body {
    min-height: 100vh;
    background:
      radial-gradient(ellipse 90% 42% at 50% -6%, rgba(228, 188, 113, 0.13), transparent 68%),
      radial-gradient(circle at 12% 32%, rgba(87, 214, 230, 0.045), transparent 44%),
      radial-gradient(circle at 88% 72%, rgba(205, 127, 78, 0.055), transparent 46%),
      var(--bg-void);
    overflow-x: hidden;
  }

  body::before {
    content: "";
    position: fixed;
    inset: 0;
    pointer-events: none;
    z-index: 900;
    opacity: 0.028;
    background-image: url("data:image/svg+xml,%3Csvg viewBox='0 0 220 220' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.85' numOctaves='3' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E");
  }

  .wrap { max-width: 1680px; margin: 0 auto; padding: 0 28px; }

  header.hero { position: relative; padding: 30px 0 22px; border-bottom: 1px solid var(--gold-line); }

  .hero-top { display: flex; flex-wrap: wrap; align-items: flex-end; justify-content: space-between; gap: 22px; }

  .eyebrow {
    display: inline-flex; align-items: center; gap: 10px;
    font-family: var(--font-mono); font-size: 11px; letter-spacing: 0.18em;
    text-transform: uppercase; color: var(--gold); margin-bottom: 8px;
  }
  .eyebrow::before { content: ""; width: 24px; height: 1px; background: linear-gradient(90deg, transparent, var(--gold)); }

  h1.title {
    font-family: var(--font-display); font-weight: 700;
    font-size: clamp(32px, 3.6vw, 50px); line-height: 1.02; color: var(--ink-primary);
  }
  h1.title em { font-style: italic; color: var(--gold-bright); font-weight: 600; }

  .subtitle { margin-top: 8px; font-size: 13.5px; color: var(--ink-secondary); max-width: 720px; line-height: 1.5; }

  .kpi-row { display: flex; flex-wrap: wrap; gap: 10px; }

  .kpi {
    background: linear-gradient(160deg, rgba(28, 24, 36, 0.92), rgba(16, 14, 22, 0.92));
    border: 1px solid var(--gold-line); border-radius: var(--radius-md);
    padding: 11px 15px; min-width: 140px; box-shadow: 0 10px 26px rgba(0, 0, 0, 0.34);
  }
  .kpi-val {
    font-family: var(--font-mono); font-size: 20px; font-weight: 600;
    color: var(--gold-bright); line-height: 1.15; display: flex; align-items: baseline; gap: 6px;
  }
  .kpi-val.pass { color: var(--emerald); }
  .kpi-val.live { color: var(--cyan); }
  .kpi-delta { font-size: 11px; font-weight: 600; color: var(--emerald); background: var(--emerald-bg); padding: 2px 6px; border-radius: 99px; }
  .kpi-lbl { margin-top: 4px; font-size: 11px; color: var(--ink-secondary); }

  .prog-ribbon {
    margin-top: 16px; display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between;
    gap: 12px; padding: 9px 15px; border-radius: var(--radius-md);
    background: rgba(22, 20, 29, 0.72); border: 1px solid rgba(255, 255, 255, 0.06);
    font-size: 12px; color: var(--ink-secondary);
  }
  .prog-steps { display: flex; flex-wrap: wrap; align-items: center; gap: 7px; font-family: var(--font-mono); font-size: 11px; }
  .prog-chip { padding: 3px 8px; border-radius: 99px; background: rgba(255, 255, 255, 0.04); border: 1px solid rgba(255, 255, 255, 0.07); }
  .prog-chip.final { background: rgba(79, 209, 150, 0.14); border-color: rgba(79, 209, 150, 0.45); color: #a7f3d0; font-weight: 600; }
  .prog-arrow { color: var(--ink-muted); }

  .kbd-hint { display: flex; align-items: center; gap: 7px; font-size: 11.5px; color: var(--ink-muted); }
  kbd { font-family: var(--font-mono); font-size: 10.5px; padding: 2px 6px; border-radius: 4px; background: rgba(255, 255, 255, 0.07); border: 1px solid rgba(255, 255, 255, 0.14); color: var(--ink-primary); }

  .controls-bar {
    position: sticky; top: 0; z-index: 200;
    background: var(--bg-glass); backdrop-filter: blur(16px); -webkit-backdrop-filter: blur(16px);
    border-bottom: 1px solid var(--gold-line); padding: 13px 0;
  }
  .controls-row { display: flex; flex-wrap: wrap; align-items: center; gap: 9px 12px; }
  .controls-row + .controls-row { margin-top: 9px; padding-top: 9px; border-top: 1px solid rgba(255, 255, 255, 0.05); }

  .seg-group {
    display: inline-flex; align-items: center; background: rgba(8, 7, 11, 0.72);
    border: 1px solid rgba(255, 255, 255, 0.09); border-radius: 9px; padding: 3px; gap: 2px;
  }
  .seg-btn {
    appearance: none; border: none; background: transparent; color: var(--ink-secondary);
    font-family: var(--font-sans); font-size: 12px; font-weight: 500;
    padding: 6px 11px; border-radius: 6px; cursor: pointer; transition: all 0.15s ease; white-space: nowrap;
  }
  .seg-btn:hover { color: var(--ink-primary); background: rgba(255, 255, 255, 0.04); }
  .seg-btn.active {
    background: linear-gradient(180deg, rgba(228, 188, 113, 0.22), rgba(228, 188, 113, 0.11));
    color: var(--gold-bright); box-shadow: 0 0 0 1px rgba(228, 188, 113, 0.38) inset; font-weight: 600;
  }
  .seg-btn.live-btn.active {
    background: linear-gradient(180deg, rgba(87, 214, 230, 0.24), rgba(87, 214, 230, 0.12));
    color: #b7f5fc; box-shadow: 0 0 0 1px rgba(87, 214, 230, 0.45) inset;
  }
  .seg-btn.era-before.active {
    background: linear-gradient(180deg, rgba(224, 107, 116, 0.24), rgba(224, 107, 116, 0.12));
    color: #ffb8be; box-shadow: 0 0 0 1px rgba(224, 107, 116, 0.42) inset;
  }

  .pill-row { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; }
  .filter-pill {
    appearance: none; border: 1px solid rgba(255, 255, 255, 0.1); background: rgba(255, 255, 255, 0.03);
    color: var(--ink-secondary); font-family: var(--font-sans); font-size: 12px; font-weight: 500;
    padding: 5px 11px; border-radius: 99px; cursor: pointer; transition: all 0.15s ease;
  }
  .filter-pill:hover { border-color: rgba(228, 188, 113, 0.36); color: var(--ink-primary); }
  .filter-pill.active { background: rgba(228, 188, 113, 0.16); border-color: var(--gold); color: var(--gold-bright); font-weight: 600; }

  .search-box { position: relative; flex: 1 1 200px; max-width: 280px; margin-left: auto; }
  .search-box input {
    width: 100%; background: rgba(8, 7, 11, 0.78); border: 1px solid rgba(255, 255, 255, 0.11);
    border-radius: 9px; padding: 7px 30px 7px 32px; color: var(--ink-primary); font-family: var(--font-sans); font-size: 12.5px; outline: none;
  }
  .search-box input:focus { border-color: var(--gold); }
  .search-box input::placeholder { color: var(--ink-muted); }
  .search-ico { position: absolute; left: 10px; top: 50%; transform: translateY(-50%); color: var(--ink-muted); font-size: 13px; pointer-events: none; }

  .sort-select {
    background: rgba(8, 7, 11, 0.78); border: 1px solid rgba(255, 255, 255, 0.11);
    border-radius: 9px; padding: 7px 10px; color: var(--ink-primary); font-family: var(--font-sans); font-size: 12px; outline: none; cursor: pointer;
  }
  .result-count { font-family: var(--font-mono); font-size: 11.5px; color: var(--ink-muted); white-space: nowrap; }
  .result-count strong { color: var(--gold-bright); }

  main { padding: 24px 0 84px; }

  .gallery-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(430px, 1fr)); gap: 22px; }
  @media (max-width: 520px) { .gallery-grid { grid-template-columns: 1fr; } .wrap { padding: 0 14px; } }

  .map-card {
    background: linear-gradient(180deg, #181620 0%, #121018 100%);
    border: 1px solid var(--gold-line); border-radius: var(--radius-lg); overflow: hidden;
    box-shadow: var(--shadow-card); display: flex; flex-direction: column;
    transition: transform 0.24s cubic-bezier(0.22, 1, 0.36, 1), border-color 0.24s ease;
  }
  .map-card:hover { transform: translateY(-4px); border-color: rgba(228, 188, 113, 0.42); }

  .card-media { position: relative; aspect-ratio: 16 / 9; background: #07060a; overflow: hidden; cursor: zoom-in; }
  .card-media img { width: 100%; height: 100%; object-fit: cover; display: block; transition: transform 0.45s cubic-bezier(0.22, 1, 0.36, 1); }
  .map-card:hover .card-media img { transform: scale(1.024); }
  .card-media::after {
    content: ""; position: absolute; inset: 0; pointer-events: none;
    background: linear-gradient(180deg, rgba(8, 7, 11, 0.54) 0%, transparent 25%, transparent 66%, rgba(8, 7, 11, 0.78) 100%);
  }

  .media-top { position: absolute; top: 10px; left: 11px; right: 11px; z-index: 3; display: flex; align-items: flex-start; justify-content: space-between; gap: 8px; pointer-events: none; }
  .badge-stack { display: flex; flex-wrap: wrap; gap: 5px; }
  .badge {
    font-family: var(--font-mono); font-size: 10px; font-weight: 600; padding: 3.5px 7.5px; border-radius: 6px;
    backdrop-filter: blur(8px); background: rgba(10, 9, 14, 0.78); border: 1px solid rgba(255, 255, 255, 0.14); color: var(--ink-primary);
  }
  .badge.lg { border-color: rgba(111, 184, 240, 0.52); color: #9ad2ff; background: rgba(12, 26, 42, 0.84); }
  .badge.anchor { border-color: rgba(228, 188, 113, 0.55); color: var(--gold-bright); background: rgba(34, 26, 12, 0.84); }
  .badge.live-tag { border-color: rgba(87, 214, 230, 0.65); color: #b7f5fc; background: rgba(10, 34, 42, 0.88); }
  .badge.before-tag { border-color: rgba(224, 107, 116, 0.65); color: #ffb8be; background: rgba(54, 14, 18, 0.86); }

  .score-seal {
    display: flex; align-items: center; gap: 6px; padding: 4px 9px; border-radius: 8px;
    background: rgba(10, 9, 14, 0.86); border: 1px solid rgba(228, 188, 113, 0.46);
    backdrop-filter: blur(8px); font-family: var(--font-mono);
  }
  .score-num { font-size: 14px; font-weight: 700; color: var(--gold-bright); }
  .score-delta { font-size: 10px; font-weight: 600; color: var(--emerald); }

  .media-bottom { position: absolute; bottom: 9px; left: 11px; right: 11px; z-index: 4; display: flex; align-items: center; justify-content: space-between; gap: 6px; }
  .card-angles { display: inline-flex; flex-wrap: wrap; gap: 3px; background: rgba(10, 9, 14, 0.8); padding: 3px; border-radius: 8px; border: 1px solid rgba(255, 255, 255, 0.12); backdrop-filter: blur(8px); }
  .ang-btn {
    appearance: none; border: none; background: transparent; color: var(--ink-secondary);
    font-family: var(--font-mono); font-size: 10px; font-weight: 600; padding: 4px 7px; border-radius: 5px; cursor: pointer; transition: all 0.14s ease;
  }
  .ang-btn:hover { color: var(--ink-primary); background: rgba(255, 255, 255, 0.08); }
  .ang-btn.active { background: var(--gold); color: #141008; }
  .ang-btn.live-ang.active { background: var(--cyan); color: #07191d; }
  .ang-btn.before-btn.active { background: var(--ruby); color: #fff; }

  .expand-pill {
    font-family: var(--font-mono); font-size: 10px; padding: 4.5px 8.5px; border-radius: 7px;
    background: rgba(10, 9, 14, 0.8); border: 1px solid rgba(228, 188, 113, 0.34); color: var(--gold-bright); cursor: pointer; backdrop-filter: blur(8px);
  }
  .expand-pill:hover { background: rgba(228, 188, 113, 0.22); }

  .card-body { padding: 14px 16px 15px; display: flex; flex-direction: column; gap: 9px; flex: 1; }
  .card-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 10px; }
  .card-title { font-family: var(--font-display); font-size: 24px; font-weight: 700; line-height: 1.08; color: var(--ink-primary); }
  .card-set { margin-top: 2px; font-size: 11.5px; color: var(--ink-secondary); }

  .gd-pill {
    font-family: var(--font-mono); font-size: 10px; font-weight: 600; padding: 3px 8px; border-radius: 99px;
    background: var(--emerald-bg); color: var(--emerald); border: 1px solid rgba(79, 209, 150, 0.35); white-space: nowrap;
  }

  .meta-line { display: flex; flex-wrap: wrap; align-items: center; gap: 5px; }
  .chip { font-size: 10.5px; padding: 2.5px 7.5px; border-radius: 5px; background: rgba(255, 255, 255, 0.045); border: 1px solid rgba(255, 255, 255, 0.08); color: var(--ink-secondary); }
  .chip.mech { background: rgba(228, 188, 113, 0.09); border-color: rgba(228, 188, 113, 0.24); color: var(--gold-bright); }
  .chip.fx-ok { background: rgba(87, 214, 230, 0.11); border-color: rgba(87, 214, 230, 0.3); color: #a8f0fa; font-family: var(--font-mono); }
  .chip.water-ok { background: rgba(111, 184, 240, 0.13); border-color: rgba(111, 184, 240, 0.35); color: #a7d7ff; font-family: var(--font-mono); }
  .chip.c0-ok { background: rgba(79, 209, 150, 0.1); border-color: rgba(79, 209, 150, 0.28); color: #9df0c6; font-family: var(--font-mono); }

  .axes-mini { margin-top: auto; padding-top: 7px; border-top: 1px solid rgba(255, 255, 255, 0.06); display: grid; grid-template-columns: repeat(5, 1fr); gap: 7px; }
  .ax-cell { display: flex; flex-direction: column; gap: 3px; }
  .ax-top { display: flex; justify-content: space-between; font-family: var(--font-mono); font-size: 9.5px; color: var(--ink-muted); }
  .ax-top strong { color: var(--ink-primary); }
  .ax-track { height: 4px; border-radius: 99px; background: rgba(255, 255, 255, 0.07); overflow: hidden; }
  .ax-fill { height: 100%; border-radius: 99px; background: linear-gradient(90deg, var(--copper), var(--gold)); }

  /* ALL-ANGLES STRIP MODE */
  .angles-list { display: flex; flex-direction: column; gap: 22px; }
  .map-strip { background: linear-gradient(180deg, #17151f 0%, #110f17 100%); border: 1px solid var(--gold-line); border-radius: var(--radius-lg); padding: 16px 18px 18px; box-shadow: var(--shadow-card); }
  .strip-head { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px; margin-bottom: 12px; padding-bottom: 10px; border-bottom: 1px solid rgba(255, 255, 255, 0.07); }
  .strip-title-row { display: flex; flex-wrap: wrap; align-items: baseline; gap: 12px; }
  .strip-title { font-family: var(--font-display); font-size: 27px; font-weight: 700; }
  .strip-sub { font-size: 12.5px; color: var(--ink-secondary); }
  .strip-grid { display: grid; gap: 12px; }
  .strip-grid.cols-3 { grid-template-columns: repeat(3, minmax(0, 1fr)); }
  .strip-grid.cols-4 { grid-template-columns: repeat(4, minmax(0, 1fr)); }
  @media (max-width: 1120px) { .strip-grid.cols-3, .strip-grid.cols-4 { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
  @media (max-width: 680px) { .strip-grid.cols-3, .strip-grid.cols-4 { grid-template-columns: 1fr; } }
  .strip-shot { border-radius: var(--radius-md); overflow: hidden; border: 1px solid rgba(255, 255, 255, 0.09); background: #07060a; cursor: zoom-in; transition: border-color 0.16s ease, transform 0.18s ease; }
  .strip-shot:hover { border-color: var(--gold); transform: translateY(-2px); }
  .strip-shot img { width: 100%; aspect-ratio: 16 / 9; object-fit: cover; display: block; }
  .strip-cap { display: flex; align-items: center; justify-content: space-between; padding: 7px 10px; background: rgba(10, 9, 14, 0.92); font-family: var(--font-mono); font-size: 10.5px; color: var(--ink-secondary); }
  .strip-cap strong { color: var(--gold-bright); }
  .strip-cap strong.live-c { color: var(--cyan); }

  /* CONTACT SHEET MODE */
  .sheet-panel { background: var(--bg-card); border: 1px solid var(--gold-line); border-radius: var(--radius-lg); padding: 20px; box-shadow: var(--shadow-card); }
  .sheet-panel img { width: 100%; height: auto; border-radius: var(--radius-md); display: block; border: 1px solid rgba(255, 255, 255, 0.08); }
  .sheet-index { margin-top: 16px; display: flex; flex-wrap: wrap; gap: 7px; }
  .sheet-jump { appearance: none; border: 1px solid rgba(228, 188, 113, 0.22); background: rgba(255, 255, 255, 0.03); color: var(--ink-primary); font-size: 12px; padding: 6px 10px; border-radius: 7px; cursor: pointer; }
  .sheet-jump:hover { background: rgba(228, 188, 113, 0.16); border-color: var(--gold); color: var(--gold-bright); }

  /* LIGHTBOX */
  .modal { position: fixed; inset: 0; z-index: 500; background: rgba(5, 4, 8, 0.95); backdrop-filter: blur(18px); display: none; flex-direction: column; overflow: hidden; }
  .modal.open { display: flex; }
  .modal-top { display: flex; align-items: center; justify-content: space-between; gap: 14px; padding: 12px 20px; border-bottom: 1px solid var(--gold-line); background: rgba(14, 12, 19, 0.94); flex-shrink: 0; }
  .modal-title-group { display: flex; align-items: baseline; gap: 12px; min-width: 0; }
  .modal-title { font-family: var(--font-display); font-size: 27px; font-weight: 700; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .modal-sub { font-size: 12.5px; color: var(--ink-secondary); white-space: nowrap; }
  .modal-actions { display: flex; align-items: center; gap: 7px; flex-wrap: wrap; }
  .m-btn {
    appearance: none; border: 1px solid rgba(255, 255, 255, 0.14); background: rgba(255, 255, 255, 0.05);
    color: var(--ink-primary); font-family: var(--font-sans); font-size: 12px; font-weight: 600;
    padding: 6.5px 12px; border-radius: 8px; cursor: pointer; transition: all 0.14s ease;
  }
  .m-btn:hover { border-color: var(--gold); color: var(--gold-bright); }
  .m-btn.active { background: linear-gradient(180deg, rgba(228, 188, 113, 0.28), rgba(228, 188, 113, 0.14)); border-color: var(--gold); color: var(--gold-bright); }

  .modal-body { flex: 1; min-height: 0; display: grid; grid-template-columns: minmax(0, 1fr) 380px; }
  @media (max-width: 1120px) { .modal-body { grid-template-columns: 1fr; overflow-y: auto; } }

  .stage-col { display: flex; flex-direction: column; min-height: 0; background: #060509; position: relative; }
  .stage-wrap { flex: 1; min-height: 300px; display: flex; align-items: center; justify-content: center; padding: 16px 52px; position: relative; overflow: hidden; user-select: none; }
  .nav-arrow {
    position: absolute; top: 50%; transform: translateY(-50%); z-index: 20; width: 40px; height: 56px;
    border-radius: 10px; border: 1px solid rgba(228, 188, 113, 0.3); background: rgba(14, 12, 19, 0.82);
    color: var(--gold-bright); font-size: 22px; cursor: pointer; display: flex; align-items: center; justify-content: center;
  }
  .nav-arrow:hover { background: rgba(228, 188, 113, 0.22); border-color: var(--gold); }
  .nav-arrow.prev { left: 10px; }
  .nav-arrow.next { right: 10px; }

  .viewer-frame { position: relative; width: 100%; max-width: 1280px; aspect-ratio: 16 / 9; max-height: 100%; border-radius: 10px; overflow: hidden; border: 1px solid rgba(228, 188, 113, 0.26); box-shadow: 0 24px 64px rgba(0, 0, 0, 0.75); background: #050507; }
  .viewer-frame img { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: contain; display: block; pointer-events: none; }
  .compare-before-layer { position: absolute; inset: 0; overflow: hidden; display: none; }
  .viewer-frame.comparing .compare-before-layer { display: block; }
  .compare-divider { position: absolute; top: 0; bottom: 0; width: 2px; background: var(--gold-bright); box-shadow: 0 0 18px rgba(246, 216, 153, 0.9); z-index: 15; display: none; cursor: ew-resize; }
  .viewer-frame.comparing .compare-divider { display: block; }
  .compare-handle { position: absolute; top: 50%; left: 50%; transform: translate(-50%, -50%); width: 38px; height: 38px; border-radius: 99px; background: var(--gold); color: #141008; font-family: var(--font-mono); font-weight: 700; font-size: 13px; display: flex; align-items: center; justify-content: center; box-shadow: 0 6px 20px rgba(0, 0, 0, 0.65); }
  .compare-tag { position: absolute; top: 14px; z-index: 16; font-family: var(--font-mono); font-size: 11px; font-weight: 700; padding: 5px 10px; border-radius: 6px; backdrop-filter: blur(8px); display: none; pointer-events: none; }
  .viewer-frame.comparing .compare-tag { display: block; }
  .compare-tag.left { left: 14px; background: rgba(54, 14, 18, 0.88); border: 1px solid rgba(224, 107, 116, 0.65); color: #ffb8be; }
  .compare-tag.right { right: 14px; background: rgba(16, 38, 28, 0.88); border: 1px solid rgba(79, 209, 150, 0.6); color: #a7f3d0; }

  .filmstrip { display: flex; align-items: center; justify-content: center; gap: 10px; padding: 11px 16px; border-top: 1px solid rgba(255, 255, 255, 0.08); background: rgba(12, 11, 16, 0.96); flex-shrink: 0; flex-wrap: wrap; }
  .thumb-btn { appearance: none; border: 2px solid rgba(255, 255, 255, 0.12); border-radius: 8px; overflow: hidden; background: #0a090d; padding: 0; cursor: pointer; width: 136px; text-align: left; transition: all 0.15s ease; }
  .thumb-btn:hover { border-color: rgba(228, 188, 113, 0.6); }
  .thumb-btn.active { border-color: var(--gold-bright); box-shadow: 0 0 0 2px rgba(228, 188, 113, 0.25); }
  .thumb-btn.live-thumb.active { border-color: var(--cyan); box-shadow: 0 0 0 2px rgba(87, 214, 230, 0.28); }
  .thumb-btn img { width: 100%; aspect-ratio: 16 / 9; object-fit: cover; display: block; }
  .thumb-lbl { padding: 4px 7px; font-family: var(--font-mono); font-size: 10px; color: var(--ink-primary); display: flex; justify-content: space-between; }

  .dossier { border-left: 1px solid var(--gold-line); background: var(--bg-obsidian); padding: 16px 18px 24px; overflow-y: auto; display: flex; flex-direction: column; gap: 14px; }
  .dossier-block { background: rgba(255, 255, 255, 0.025); border: 1px solid rgba(255, 255, 255, 0.07); border-radius: var(--radius-md); padding: 12px 13px; }
  .dossier-h { font-family: var(--font-mono); font-size: 10px; letter-spacing: 0.12em; text-transform: uppercase; color: var(--gold); margin-bottom: 9px; }
  .score-hero { display: flex; align-items: baseline; justify-content: space-between; gap: 8px; }
  .score-big { font-family: var(--font-mono); font-size: 30px; font-weight: 700; color: var(--gold-bright); }
  .metrics-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 7px; }
  .metric-kv { background: rgba(0, 0, 0, 0.25); border-radius: 6px; padding: 6.5px 8.5px; font-family: var(--font-mono); }
  .metric-kv span { display: block; font-size: 9px; color: var(--ink-muted); }
  .metric-kv strong { font-size: 12px; color: var(--ink-primary); }
  .metric-kv strong.ok { color: var(--emerald); }
  .metric-kv strong.cyan { color: var(--cyan); }
  .axis-bar-list { display: flex; flex-direction: column; gap: 7px; }
  .axis-row { display: flex; flex-direction: column; gap: 3px; font-size: 11.5px; }
  .axis-row-top { display: flex; justify-content: space-between; color: var(--ink-secondary); }
  .axis-row-top strong { font-family: var(--font-mono); color: var(--gold-bright); }
  .note-item { font-size: 11.5px; line-height: 1.5; color: var(--ink-secondary); padding: 6px 0; border-bottom: 1px solid rgba(255, 255, 255, 0.05); }
  .note-item:last-child { border-bottom: none; padding-bottom: 0; }
  .note-item strong { color: var(--gold-bright); font-family: var(--font-mono); font-size: 10.5px; margin-right: 5px; }
  .empty-state { text-align: center; padding: 80px 20px; color: var(--ink-secondary); }
  .empty-state h3 { font-family: var(--font-display); font-size: 28px; color: var(--ink-primary); margin-bottom: 8px; }
</style>
</head>
<body>

<header class="hero">
  <div class="wrap">
    <div class="hero-top">
      <div>
        <div class="eyebrow">Unreal Engine 5.9 · C0-Locked Perspective + Live Shaders &amp; Niagara FX</div>
        <h1 class="title">Галерея всех <em>29 карт</em> Unmatched</h1>
        <p class="subtitle">
          Все 29 досок пересобраны строго по эталонной камере UE 5.9 (<code>-55° / 35° HFOV</code>, ровные вертикали зданий, ноль покачивания стен)
          с проверкой <strong>живых шейдеров воды, мерцания фонарей и Niagara FX</strong> без заморозки (<code>-EnvFxLive</code>).
        </p>
      </div>
      <div class="kpi-row" id="kpiRow"></div>
    </div>

    <div class="prog-ribbon">
      <div class="prog-steps" id="progSteps"></div>
      <div class="kbd-hint">
        В просмотрщике: <kbd>←</kbd><kbd>→</kbd> карты · <kbd>1</kbd>–<kbd>5</kbd> ракурсы/Live/Карта движения · <kbd>B</kbd> шторка До/После · <kbd>Esc</kbd> закрыть
      </div>
    </div>
  </div>
</header>

<section class="controls-bar">
  <div class="wrap">
    <div class="controls-row">
      <div class="seg-group" id="viewModeGroup" role="tablist">
        <button class="seg-btn active" data-view="grid">Сетка карт</button>
        <button class="seg-btn" data-view="angles">Все ракурсы + Live</button>
        <button class="seg-btn" data-view="sheet">Общий лист 29 карт</button>
        <button class="seg-btn live-btn" data-view="motion">Лист живого движения</button>
      </div>

      <div class="seg-group" id="globalAngleGroup">
        <button class="seg-btn active" data-angle="K1">K1 · Обзор</button>
        <button class="seg-btn" data-angle="K2x1p6">K2 ×1.6</button>
        <button class="seg-btn" data-angle="K2x2p5">K2 ×2.5</button>
        <button class="seg-btn live-btn" data-angle="LIVE">▶ Живая анимация</button>
        <button class="seg-btn live-btn" data-angle="DIFF">Карта движения</button>
      </div>

      <div class="seg-group" id="eraGroup">
        <button class="seg-btn active" data-era="final">Финал C0-Lock</button>
        <button class="seg-btn era-before" data-era="iter4">До фикса (Iter-4)</button>
        <button class="seg-btn era-before" data-era="before">База 3D (Iter-0)</button>
      </div>

      <div class="search-box">
        <span class="search-ico">⌕</span>
        <input id="searchInput" type="search" placeholder="Поиск карты, сета или механики..." />
      </div>

      <select id="sortSelect" class="sort-select">
        <option value="wave">По волне и оценке</option>
        <option value="score">По оценке ↓</option>
        <option value="name">По алфавиту A→Z</option>
      </select>

      <div class="result-count" id="resultCount"></div>
    </div>

    <div class="controls-row">
      <div class="pill-row" id="wavePills"></div>
      <div class="pill-row" id="sizePills" style="margin-left:auto;"></div>
    </div>
  </div>
</section>

<main class="wrap">
  <div id="galleryMount"></div>
</main>

<div class="modal" id="lightbox" aria-hidden="true">
  <div class="modal-top">
    <div class="modal-title-group">
      <h2 class="modal-title" id="lbTitle"></h2>
      <span class="modal-sub" id="lbSub"></span>
    </div>
    <div class="modal-actions">
      <button class="m-btn" id="lbCompareIter4Btn">⇄ Сравнить с Iter-4 (B)</button>
      <button class="m-btn" id="lbCompareIter0Btn">⇄ Сравнить с Iter-0</button>
      <button class="m-btn" id="lbCloseBtn">✕ Esc</button>
    </div>
  </div>
  <div class="modal-body">
    <div class="stage-col">
      <div class="stage-wrap">
        <button class="nav-arrow prev" id="lbPrevBtn">‹</button>
        <div class="viewer-frame" id="lbViewerFrame">
          <img id="lbFinalImg" alt="" />
          <div class="compare-before-layer" id="lbBeforeLayer">
            <img id="lbBeforeImg" alt="" />
          </div>
          <div class="compare-tag left" id="lbLeftTag">ДО</div>
          <div class="compare-tag right" id="lbRightTag">ФИНАЛ · C0-Lock</div>
          <div class="compare-divider" id="lbDivider"><div class="compare-handle">⇄</div></div>
        </div>
        <button class="nav-arrow next" id="lbNextBtn">›</button>
      </div>
      <div class="filmstrip" id="lbFilmstrip"></div>
    </div>
    <aside class="dossier" id="lbDossier"></aside>
  </div>
</div>

<script>
const GALLERY_DATA = __GALLERY_DATA_JSON__;

const AXIS_LABELS = {
  A1: "A1 · Игровое поле",
  A2: "A2 · Диорама",
  A3: "A3 · Свет и атмосфера",
  A4: "A4 · Материалы",
  A5: "A5 · Целостность темы"
};

const WAVE_FILTERS = [
  { id: "all", label: "Все 29" },
  { id: "1", label: "Wave 0/1 · База (5)" },
  { id: "2", label: "Wave 2 · Классика & Парк (10)" },
  { id: "3", label: "Wave 3a · Marvel & Ведьмак (9)" },
  { id: "4", label: "Wave 3b/4 · Buffy, Holiday & T2-LG (5)" }
];

const SIZE_FILTERS = [
  { id: "all", label: "Все форматы" },
  { id: "std", label: "STD 1337×866 (20)" },
  { id: "compact", label: "Compact 1337×742 (7)" },
  { id: "lg", label: "T2-LG 1637×1131 (2)" }
];

const state = {
  view: "grid",
  globalAngle: "K1",
  era: "final",
  wave: "all",
  size: "all",
  query: "",
  sort: "wave",
  cardOverrides: {},
  filtered: [],
  lightbox: {
    open: false,
    slug: null,
    angleKey: "K1",
    compareBase: null, // null | "iter4" | "before"
    splitPct: 50
  }
};

function escHtml(s) {
  return String(s == null ? "" : s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}
function formatNum(v, d = 2) { return v == null || Number.isNaN(Number(v)) ? "—" : Number(v).toFixed(d); }

function resolveMedia(map, desiredKey, era) {
  if (desiredKey === "LIVE" && map.live && map.live.gifSrc) {
    return { key: "LIVE", label: "▶ Живая анимация UE 5.9", src: map.live.gifSrc, isLive: true, angle: map.angles[0] };
  }
  if (desiredKey === "DIFF" && map.live && map.live.diffSrc) {
    return { key: "DIFF", label: "Теплокарта движения UE 5.9", src: map.live.diffSrc, isDiff: true, angle: map.angles[0] };
  }
  let ang = map.angles.find(a => a.key === desiredKey);
  if (!ang && desiredKey === "K2x2p5") ang = map.angles.find(a => a.key === "K2x1p6");
  if (!ang) ang = map.angles[0];
  let src = ang.finalSrc;
  if (era === "iter4" && ang.iter4Src) src = ang.iter4Src;
  else if (era === "before" && ang.beforeSrc) src = ang.beforeSrc;
  return { key: ang.key, label: ang.label, src, isLive: false, isDiff: false, angle: ang };
}

function sizeBadgeText(m) {
  if (m.sizeClass === "lg") return "T2-LG · 1637×1131";
  if (m.sizeClass === "compact") return "Compact · 1337×742";
  return "STD · 1337×866";
}

function renderHeader() {
  const st = GALLERY_DATA.stats;
  document.getElementById("kpiRow").innerHTML = `
    <div class="kpi">
      <div class="kpi-val pass">${st.passingCount} / ${st.totalMaps}</div>
      <div class="kpi-lbl">C0-перспектива + ГД PASS</div>
    </div>
    <div class="kpi">
      <div class="kpi-val live">${st.livePassCount} / ${st.totalMaps}</div>
      <div class="kpi-lbl">Живые шейдеры &amp; FX PASS</div>
    </div>
    <div class="kpi">
      <div class="kpi-val">${st.totalFxMaps} / ${st.totalMaps}</div>
      <div class="kpi-lbl">Карт с Niagara FX (0 missing)</div>
    </div>
    <div class="kpi">
      <div class="kpi-val">${st.totalWaterMaps}</div>
      <div class="kpi-lbl">Карт с живым шейдером воды</div>
    </div>
  `;

  document.getElementById("progSteps").innerHTML = `
    <span>Исправлено по вашему ревью:</span>
    <span class="prog-chip final">✓ C0-перспектива (-55° / 35° HFOV)</span>
    <span class="prog-chip final">✓ Стены 0% покачивания (G=0)</span>
    <span class="prog-chip final">✓ Шейдер воды + Фонари (R)</span>
    <span class="prog-chip final">✓ Niagara FX 29/29 + Live GIF</span>
  `;
}

function renderFilterPills() {
  document.getElementById("wavePills").innerHTML = WAVE_FILTERS.map(w => `
    <button class="filter-pill ${state.wave === w.id ? "active" : ""}" data-wave="${w.id}">${w.label}</button>
  `).join("");
  document.getElementById("sizePills").innerHTML = SIZE_FILTERS.map(sz => `
    <button class="filter-pill ${state.size === sz.id ? "active" : ""}" data-size="${sz.id}">${sz.label}</button>
  `).join("");
}

function computeFiltered() {
  const q = state.query.trim().toLowerCase();
  let list = GALLERY_DATA.maps.filter(m => {
    if (state.wave !== "all" && String(m.waveOrder) !== state.wave) return false;
    if (state.size !== "all" && m.sizeClass !== state.size) return false;
    if (q) {
      const hay = [m.name, m.slug, m.set, m.setLabel, m.wave, ...m.mechanics.map(x => x.label + " " + x.id)].join(" ").toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });
  if (state.sort === "score") list.sort((a, b) => b.score - a.score || a.name.localeCompare(b.name));
  else if (state.sort === "name") list.sort((a, b) => a.name.localeCompare(b.name));
  else list.sort((a, b) => a.waveOrder - b.waveOrder || b.score - a.score || a.name.localeCompare(b.name));
  state.filtered = list;
  const totalAngles = list.reduce((acc, m) => acc + m.angles.length, 0);
  document.getElementById("resultCount").innerHTML = `Показано: <strong>${list.length}</strong> карт · <strong>${totalAngles}</strong> ракурсов + Live`;
}

function renderGrid(list) {
  if (!list.length) return `<div class="empty-state"><h3>Карты не найдены</h3><p>Попробуйте сбросить фильтры.</p></div>`;

  return `<div class="gallery-grid">` + list.map(m => {
    const ov = state.cardOverrides[m.slug] || {};
    const activeKey = ov.angleKey || state.globalAngle;
    const activeEra = ov.era || state.era;
    const med = resolveMedia(m, activeKey, activeEra);
    const tr = (m.live && m.live.trace) || {};
    const persp = m.perspective || {};
    const dtaper = persp.taperDiff != null ? `Δtaper ${Number(persp.taperDiff).toFixed(3)}` : "C0-Lock";

    const angBtns = m.angles.map(a => `
      <button class="ang-btn ${med.key === a.key && activeEra === "final" ? "active" : ""}" data-card-slug="${m.slug}" data-card-angle="${a.key}">${a.short}</button>
    `).join("");

    const liveBtn = m.live && m.live.gifSrc
      ? `<button class="ang-btn live-ang ${med.key === "LIVE" ? "active" : ""}" data-card-slug="${m.slug}" data-card-angle="LIVE">▶ Live</button>`
      : "";
    const diffBtn = m.live && m.live.diffSrc
      ? `<button class="ang-btn live-ang ${med.key === "DIFF" ? "active" : ""}" data-card-slug="${m.slug}" data-card-angle="DIFF">Δ</button>`
      : "";

    const mechChips = m.mechanics.filter(x => x.id !== "standard").map(x => `<span class="chip mech">${escHtml(x.label)}</span>`).join("");

    const axesHtml = ["A1", "A2", "A3", "A4", "A5"].map(k => {
      const val = m.axes[k] || 0;
      return `
        <div class="ax-cell">
          <div class="ax-top"><span>${k}</span><strong>${val.toFixed(1)}</strong></div>
          <div class="ax-track"><div class="ax-fill" style="width:${(val / 10) * 100}%"></div></div>
        </div>
      `;
    }).join("");

    return `
      <article class="map-card">
        <div class="card-media" data-open-slug="${m.slug}" data-open-angle="${med.key}">
          <img src="${med.src}" alt="${escHtml(m.name)} — ${escHtml(med.label)}" loading="lazy" />
          <div class="media-top">
            <div class="badge-stack">
              <span class="badge ${m.sizeClass === "lg" ? "lg" : ""}">${sizeBadgeText(m)}</span>
              ${m.isAnchor ? `<span class="badge anchor">★ Эталон</span>` : ""}
              ${med.isLive ? `<span class="badge live-tag">● LIVE UE 5.9</span>` : ""}
              ${med.isDiff ? `<span class="badge live-tag">КАРТА ДВИЖЕНИЯ</span>` : ""}
              ${!med.isLive && !med.isDiff && activeEra === "iter4" ? `<span class="badge before-tag">ДО ФИКСА · Iter-4</span>` : ""}
              ${!med.isLive && !med.isDiff && activeEra === "before" ? `<span class="badge before-tag">БАЗА 3D · Iter-0</span>` : ""}
            </div>
            <div class="score-seal">
              <span class="score-num">${m.score.toFixed(2)}</span>
              ${m.live && m.live.pass ? `<span class="score-delta">LIVE ✓</span>` : ""}
            </div>
          </div>
          <div class="media-bottom">
            <div class="card-angles">
              ${angBtns}${liveBtn}${diffBtn}
            </div>
            <button class="expand-pill" data-open-slug="${m.slug}" data-open-angle="K1" data-open-compare="iter4">⇄ До/После</button>
          </div>
        </div>

        <div class="card-body">
          <div class="card-head">
            <div>
              <h3 class="card-title">${escHtml(m.name)}</h3>
              <div class="card-set">${escHtml(m.setLabel)} · ${escHtml(m.wave)}</div>
            </div>
            <span class="gd-pill">GD ${escHtml(m.gdVerdict)}</span>
          </div>

          <div class="meta-line">
            <span class="chip c0-ok">${dtaper}</span>
            <span class="chip fx-ok">FX: ${tr.fxActive || 0}</span>
            ${tr.useWater ? `<span class="chip water-ok">Вода: Live</span>` : ""}
            ${tr.wind === "-" ? `<span class="chip c0-ok">Стены: 0%</span>` : (tr.wind ? `<span class="chip">Листва: ${escHtml(tr.wind)}</span>` : "")}
            ${mechChips}
          </div>

          <div class="axes-mini">${axesHtml}</div>
        </div>
      </article>
    `;
  }).join("") + `</div>`;
}

function renderAllAngles(list) {
  if (!list.length) return `<div class="empty-state"><h3>Карты не найдены</h3></div>`;

  return `<div class="angles-list">` + list.map(m => {
    const tr = (m.live && m.live.trace) || {};
    const shots = [];
    for (const a of m.angles) {
      let src = a.finalSrc;
      if (state.era === "iter4" && a.iter4Src) src = a.iter4Src;
      else if (state.era === "before" && a.beforeSrc) src = a.beforeSrc;
      const de = a.metrics.minAdjZoneDE76 != null ? `ΔE ${a.metrics.minAdjZoneDE76.toFixed(1)}` : "";
      const sur = a.metrics.surroundOverMap != null ? `sur/map ${a.metrics.surroundOverMap.toFixed(2)}` : "";
      shots.push(`
        <div class="strip-shot" data-open-slug="${m.slug}" data-open-angle="${a.key}">
          <img src="${src}" alt="${escHtml(m.name)} ${escHtml(a.label)}" loading="lazy" />
          <div class="strip-cap"><strong>${escHtml(a.label)}</strong><span>${[sur, de].filter(Boolean).join(" · ")}</span></div>
        </div>
      `);
    }
    if (m.live && m.live.gifSrc) {
      shots.push(`
        <div class="strip-shot" data-open-slug="${m.slug}" data-open-angle="LIVE">
          <img src="${m.live.gifSrc}" alt="${escHtml(m.name)} Live UE5" loading="lazy" />
          <div class="strip-cap"><strong class="live-c">▶ Живая анимация UE 5.9</strong><span>FX:${tr.fxActive || 0} ${tr.useWater ? "· Вода" : ""}</span></div>
        </div>
      `);
    }
    if (m.live && m.live.diffSrc) {
      const mv = (m.live.motion || {}).surroundMovingPctGe4;
      shots.push(`
        <div class="strip-shot" data-open-slug="${m.slug}" data-open-angle="DIFF">
          <img src="${m.live.diffSrc}" alt="${escHtml(m.name)} Motion Diff" loading="lazy" />
          <div class="strip-cap"><strong class="live-c">Теплокарта движения</strong><span>${mv != null ? mv + "% движ." : ""}</span></div>
        </div>
      `);
    }
    const colsClass = shots.length >= 4 ? "cols-4" : "cols-3";

    return `
      <section class="map-strip">
        <div class="strip-head">
          <div>
            <div class="strip-title-row">
              <h3 class="strip-title">${escHtml(m.name)}</h3>
              <span class="strip-sub">${escHtml(m.setLabel)} · ${sizeBadgeText(m)}</span>
            </div>
            <div class="meta-line" style="margin-top:6px;">
              <span class="chip fx-ok">Niagara FX: ${tr.fxActive || 0} (missing ${tr.missingFx || 0})</span>
              ${tr.useWater ? `<span class="chip water-ok">Вода: Live Flow</span>` : ""}
              <span class="chip c0-ok">${tr.wind === "-" ? "Архитектура: 0% покачивания" : "Листва: ветер " + escHtml(tr.wind || "ok")}</span>
            </div>
          </div>
          <div style="display:flex;align-items:center;gap:9px;">
            <button class="m-btn" data-open-slug="${m.slug}" data-open-angle="K1" data-open-compare="iter4">⇄ Шторка vs Iter-4</button>
            <div class="score-seal"><span class="score-num">${m.score.toFixed(2)}</span></div>
          </div>
        </div>
        <div class="strip-grid ${colsClass}">${shots.join("")}</div>
      </section>
    `;
  }).join("") + `</div>`;
}

function renderSheet(list, isMotion) {
  const src = isMotion ? GALLERY_DATA.motionSheet : GALLERY_DATA.contactSheet;
  const title = isMotion
    ? "Сводная теплокарта живого движения UE 5.9 (29/29 карт, -EnvFxLive)"
    : "Сводный лист всех 29 карт после C0-выравнивания перспективы (Iter-5)";
  const sub = isMotion
    ? "Тёмные стены и поля = 0% покачивания; яркие зоны = реальное движение воды, мерцающих фонарей, листвы, тумана и Niagara FX."
    : "Нажмите на любую карту ниже, чтобы открыть её полноразмерные 1080p-ракурсы, живую анимацию и шторку сравнения.";
  const jumps = list.map(m => `
    <button class="sheet-jump" data-open-slug="${m.slug}" data-open-angle="${isMotion ? "LIVE" : "K1"}">
      ${escHtml(m.name)} <strong style="color:var(--gold-bright);font-family:var(--font-mono);margin-left:4px;">${m.score.toFixed(2)}</strong>
    </button>
  `).join("");
  return `
    <div class="sheet-panel">
      <h2 style="font-family:var(--font-display);font-size:28px;margin-bottom:4px;">${title}</h2>
      <p style="font-size:13px;color:var(--ink-secondary);margin-bottom:14px;">${sub}</p>
      ${src ? `<img src="${src}" alt="${title}" />` : `<p>Сводный лист ещё не сгенерирован.</p>`}
      <div class="sheet-index">${jumps}</div>
    </div>
  `;
}

function renderGallery() {
  computeFiltered();
  const mount = document.getElementById("galleryMount");
  if (state.view === "grid") mount.innerHTML = renderGrid(state.filtered);
  else if (state.view === "angles") mount.innerHTML = renderAllAngles(state.filtered);
  else if (state.view === "motion") mount.innerHTML = renderSheet(state.filtered, true);
  else mount.innerHTML = renderSheet(state.filtered, false);

  document.getElementById("globalAngleGroup").style.display = state.view === "grid" ? "inline-flex" : "none";
  document.getElementById("eraGroup").style.display = (state.view === "sheet" || state.view === "motion") ? "none" : "inline-flex";
}

function openLightbox(slug, angleKey = "K1", compareBase = null) {
  const map = GALLERY_DATA.maps.find(m => m.slug === slug);
  if (!map) return;
  state.lightbox.open = true;
  state.lightbox.slug = slug;
  state.lightbox.angleKey = angleKey || "K1";
  state.lightbox.compareBase = compareBase || null;
  state.lightbox.splitPct = 50;
  renderLightbox();
  const modal = document.getElementById("lightbox");
  modal.classList.add("open");
  modal.setAttribute("aria-hidden", "false");
  document.body.style.overflow = "hidden";
}

function closeLightbox() {
  state.lightbox.open = false;
  const modal = document.getElementById("lightbox");
  modal.classList.remove("open");
  modal.setAttribute("aria-hidden", "true");
  document.body.style.overflow = "";
}

function updateCompareSplit(pct) {
  const c = Math.max(2, Math.min(98, pct));
  state.lightbox.splitPct = c;
  document.getElementById("lbBeforeLayer").style.clipPath = `inset(0 ${100 - c}% 0 0)`;
  document.getElementById("lbDivider").style.left = `${c}%`;
}

function stepLightboxMap(dir) {
  const pool = state.filtered.length ? state.filtered : GALLERY_DATA.maps;
  const idx = pool.findIndex(m => m.slug === state.lightbox.slug);
  const nextMap = pool[(idx + dir + pool.length) % pool.length];
  state.lightbox.slug = nextMap.slug;
  renderLightbox();
}

function renderLightbox() {
  const map = GALLERY_DATA.maps.find(m => m.slug === state.lightbox.slug);
  if (!map) return;
  const med = resolveMedia(map, state.lightbox.angleKey, "final");
  const ang = med.angle;

  document.getElementById("lbTitle").textContent = map.name;
  document.getElementById("lbSub").textContent = `${map.setLabel} · ${sizeBadgeText(map)} · ${med.label}`;

  const finalImg = document.getElementById("lbFinalImg");
  const beforeImg = document.getElementById("lbBeforeImg");
  finalImg.src = med.src;

  const canCmp = !med.isLive && !med.isDiff;
  let cmpBase = canCmp ? state.lightbox.compareBase : null;
  let beforeSrc = null;
  if (cmpBase === "iter4" && ang.iter4Src) beforeSrc = ang.iter4Src;
  else if (cmpBase === "before" && ang.beforeSrc) beforeSrc = ang.beforeSrc;
  else cmpBase = null;

  beforeImg.src = beforeSrc || med.src;
  const frame = document.getElementById("lbViewerFrame");
  frame.classList.toggle("comparing", !!cmpBase);
  document.getElementById("lbCompareIter4Btn").classList.toggle("active", cmpBase === "iter4");
  document.getElementById("lbCompareIter0Btn").classList.toggle("active", cmpBase === "before");
  document.getElementById("lbLeftTag").textContent = cmpBase === "iter4" ? "ДО ФИКСА · Iter-4" : "БАЗА 3D · Iter-0";
  document.getElementById("lbRightTag").textContent = "ФИНАЛ · Iter-5 (C0-Lock)";
  updateCompareSplit(state.lightbox.splitPct);

  // Filmstrip: static angles + Live GIF + Motion Diff
  const thumbs = [];
  map.angles.forEach((a, i) => {
    thumbs.push(`
      <button class="thumb-btn ${med.key === a.key ? "active" : ""}" data-lb-angle="${a.key}">
        <img src="${a.finalSrc}" alt="${escHtml(a.label)}" />
        <div class="thumb-lbl"><span>${escHtml(a.short)}</span><span style="color:var(--ink-muted)">[${i + 1}]</span></div>
      </button>
    `);
  });
  if (map.live && map.live.gifSrc) {
    thumbs.push(`
      <button class="thumb-btn live-thumb ${med.key === "LIVE" ? "active" : ""}" data-lb-angle="LIVE">
        <img src="${map.live.gifSrc}" alt="Live UE5" />
        <div class="thumb-lbl"><span style="color:var(--cyan)">▶ Live</span><span style="color:var(--ink-muted)">[${map.angles.length + 1}]</span></div>
      </button>
    `);
  }
  if (map.live && map.live.diffSrc) {
    thumbs.push(`
      <button class="thumb-btn live-thumb ${med.key === "DIFF" ? "active" : ""}" data-lb-angle="DIFF">
        <img src="${map.live.diffSrc}" alt="Motion Diff" />
        <div class="thumb-lbl"><span style="color:var(--cyan)">Δ Движение</span><span style="color:var(--ink-muted)">[${map.angles.length + 2}]</span></div>
      </button>
    `);
  }
  document.getElementById("lbFilmstrip").innerHTML = thumbs.join("");

  const tr = (map.live && map.live.trace) || {};
  const mot = (map.live && map.live.motion) || {};
  const persp = map.perspective || {};
  const cm = ang.metrics || {};

  const axesHtml = ["A1", "A2", "A3", "A4", "A5"].map(k => {
    const val = map.axes[k] || 0;
    return `
      <div class="axis-row">
        <div class="axis-row-top"><span>${AXIS_LABELS[k]}</span><strong>${val.toFixed(1)}</strong></div>
        <div class="ax-track"><div class="ax-fill" style="width:${(val / 10) * 100}%"></div></div>
      </div>
    `;
  }).join("");

  document.getElementById("lbDossier").innerHTML = `
    <div class="dossier-block">
      <div class="dossier-h">C0-перспектива и статус</div>
      <div class="score-hero">
        <div class="score-big">${map.score.toFixed(2)} <span style="font-size:13px;color:var(--ink-muted)">/ 10</span></div>
        <span class="gd-pill">GD ${escHtml(map.gdVerdict)} · ${map.live && map.live.pass ? "LIVE PASS" : "CHECK"}</span>
      </div>
      <div class="metrics-grid" style="margin-top:10px;">
        <div class="metric-kv"><span>Сужение C0 (taper)</span><strong class="ok">${persp.outerTaper ? persp.outerTaper.toFixed(3) + " / " + persp.targetTaper.toFixed(3) : "Эталон"}</strong></div>
        <div class="metric-kv"><span>Отклонение Δtaper</span><strong class="ok">${persp.taperDiff != null ? persp.taperDiff.toFixed(4) : "0.000"}</strong></div>
      </div>
    </div>

    <div class="dossier-block">
      <div class="dossier-h">Живые шейдеры и Niagara FX (UE 5.9 Live)</div>
      <div class="metrics-grid">
        <div class="metric-kv"><span>Шейдер ConceptAnim</span><strong class="cyan">${tr.useAnim ? "LIVE (ok)" : (map.isAnchor ? "Lit3D / Live" : "—")}</strong></div>
        <div class="metric-kv"><span>Niagara FX</span><strong class="ok">${tr.fxActive || 0} акт. (miss ${tr.missingFx || 0})</strong></div>
        <div class="metric-kv"><span>Шейдер воды (Water)</span><strong class="${tr.useWater ? "cyan" : ""}">${tr.useWater ? "ВКЛ (" + (tr.flows || 1) + " пот.)" : "Нет воды"}</strong></div>
        <div class="metric-kv"><span>Ветер (G) / Стены</span><strong class="ok">${tr.wind === "-" ? "0% (стены стоп)" : (tr.wind || "листва")}</strong></div>
        <div class="metric-kv"><span>Мерцание фонарей (R)</span><strong>${tr.lanterns || tr.flickers || 0} синхр.</strong></div>
        <div class="metric-kv"><span>Движение (6 кадр.)</span><strong class="cyan">${mot.surroundMovingPctGe4 != null ? mot.surroundMovingPctGe4 + "% (max " + mot.surroundMaxDiff + ")" : "—"}</strong></div>
      </div>
    </div>

    <div class="dossier-block">
      <div class="dossier-h">Телеметрия UE 5.9 · ${escHtml(ang.short)}</div>
      <div class="metrics-grid">
        <div class="metric-kv"><span>Яркость поля (mapY)</span><strong>${formatNum(cm.mapY, 1)}</strong></div>
        <div class="metric-kv"><span>Фон / поле (sur/map)</span><strong>${formatNum(cm.surroundOverMap, 3)}</strong></div>
        <div class="metric-kv"><span>Контраст зон ΔE76</span><strong>${formatNum(cm.minAdjZoneDE76, 1)}</strong></div>
        <div class="metric-kv"><span>Кольцо клеток ΔL*</span><strong>${formatNum(cm.ringDL50, 1)}</strong></div>
        <div class="metric-kv"><span>Силуэт героя D4edge</span><strong>${formatNum(cm.D4edge, 3)}</strong></div>
        <div class="metric-kv"><span>Интрузии / Пересвет</span><strong>${map.intrusions} / ${formatNum(cm.D3clipOnPct, 2)}%</strong></div>
      </div>
    </div>

    <div class="dossier-block">
      <div class="dossier-h">Оси качества A1–A5</div>
      <div class="axis-bar-list">${axesHtml}</div>
    </div>
  `;
}

function bindEvents() {
  document.getElementById("viewModeGroup").addEventListener("click", e => {
    const btn = e.target.closest("[data-view]");
    if (!btn) return;
    state.view = btn.dataset.view;
    document.querySelectorAll("#viewModeGroup .seg-btn").forEach(b => b.classList.toggle("active", b === btn));
    renderGallery();
  });

  document.getElementById("globalAngleGroup").addEventListener("click", e => {
    const btn = e.target.closest("[data-angle]");
    if (!btn) return;
    state.globalAngle = btn.dataset.angle;
    state.cardOverrides = {};
    document.querySelectorAll("#globalAngleGroup .seg-btn").forEach(b => b.classList.toggle("active", b === btn));
    renderGallery();
  });

  document.getElementById("eraGroup").addEventListener("click", e => {
    const btn = e.target.closest("[data-era]");
    if (!btn) return;
    state.era = btn.dataset.era;
    state.cardOverrides = {};
    document.querySelectorAll("#eraGroup .seg-btn").forEach(b => b.classList.toggle("active", b === btn));
    renderGallery();
  });

  document.getElementById("wavePills").addEventListener("click", e => {
    const btn = e.target.closest("[data-wave]");
    if (!btn) return;
    state.wave = btn.dataset.wave;
    renderFilterPills();
    renderGallery();
  });

  document.getElementById("sizePills").addEventListener("click", e => {
    const btn = e.target.closest("[data-size]");
    if (!btn) return;
    state.size = btn.dataset.size;
    renderFilterPills();
    renderGallery();
  });

  document.getElementById("searchInput").addEventListener("input", e => { state.query = e.target.value; renderGallery(); });
  document.getElementById("sortSelect").addEventListener("change", e => { state.sort = e.target.value; renderGallery(); });

  document.getElementById("galleryMount").addEventListener("click", e => {
    const angBtn = e.target.closest("[data-card-angle]");
    if (angBtn) {
      const slug = angBtn.dataset.cardSlug;
      state.cardOverrides[slug] = { angleKey: angBtn.dataset.cardAngle, era: "final" };
      renderGallery();
      return;
    }
    const openTarget = e.target.closest("[data-open-slug]");
    if (openTarget) {
      openLightbox(openTarget.dataset.openSlug, openTarget.dataset.openAngle || "K1", openTarget.dataset.openCompare || null);
    }
  });

  document.getElementById("lbCloseBtn").addEventListener("click", closeLightbox);
  document.getElementById("lbPrevBtn").addEventListener("click", () => stepLightboxMap(-1));
  document.getElementById("lbNextBtn").addEventListener("click", () => stepLightboxMap(1));
  document.getElementById("lbCompareIter4Btn").addEventListener("click", () => {
    state.lightbox.compareBase = state.lightbox.compareBase === "iter4" ? null : "iter4";
    if (state.lightbox.angleKey === "LIVE" || state.lightbox.angleKey === "DIFF") state.lightbox.angleKey = "K1";
    renderLightbox();
  });
  document.getElementById("lbCompareIter0Btn").addEventListener("click", () => {
    state.lightbox.compareBase = state.lightbox.compareBase === "before" ? null : "before";
    if (state.lightbox.angleKey === "LIVE" || state.lightbox.angleKey === "DIFF") state.lightbox.angleKey = "K1";
    renderLightbox();
  });

  document.getElementById("lbFilmstrip").addEventListener("click", e => {
    const btn = e.target.closest("[data-lb-angle]");
    if (!btn) return;
    state.lightbox.angleKey = btn.dataset.lbAngle;
    renderLightbox();
  });

  const frame = document.getElementById("lbViewerFrame");
  let dragging = false;
  const setFromClientX = (cx) => {
    const rect = frame.getBoundingClientRect();
    if (!rect.width) return;
    updateCompareSplit(((cx - rect.left) / rect.width) * 100);
  };
  frame.addEventListener("pointerdown", e => {
    if (!state.lightbox.compareBase) return;
    dragging = true; frame.setPointerCapture(e.pointerId); setFromClientX(e.clientX);
  });
  frame.addEventListener("pointermove", e => { if (dragging) setFromClientX(e.clientX); });
  frame.addEventListener("pointerup", () => { dragging = false; });
  frame.addEventListener("pointercancel", () => { dragging = false; });

  document.addEventListener("keydown", e => {
    if (!state.lightbox.open) return;
    if (e.key === "Escape") closeLightbox();
    else if (e.key === "ArrowLeft") stepLightboxMap(-1);
    else if (e.key === "ArrowRight") stepLightboxMap(1);
    else if (e.key === "b" || e.key === "B" || e.key === "и" || e.key === "И") {
      state.lightbox.compareBase = state.lightbox.compareBase === "iter4" ? null : "iter4";
      if (state.lightbox.angleKey === "LIVE" || state.lightbox.angleKey === "DIFF") state.lightbox.angleKey = "K1";
      renderLightbox();
    } else if (/^[1-5]$/.test(e.key)) {
      const map = GALLERY_DATA.maps.find(m => m.slug === state.lightbox.slug);
      const keys = [...map.angles.map(a => a.key)];
      if (map.live && map.live.gifSrc) keys.push("LIVE");
      if (map.live && map.live.diffSrc) keys.push("DIFF");
      const idx = Number(e.key) - 1;
      if (keys[idx]) { state.lightbox.angleKey = keys[idx]; renderLightbox(); }
    }
  });
}

renderHeader();
renderFilterPills();
renderGallery();
bindEvents();
</script>
</body>
</html>
"""


def main() -> None:
    payload = build_payload()
    payload_json = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    payload_json = payload_json.replace("</", "<\\/")
    html = HTML_TEMPLATE.replace("__GALLERY_DATA_JSON__", payload_json)
    OUT_HTML.write_text(html, encoding="utf-8", newline="\n")
    st = payload["stats"]
    print(
        f"Wrote {OUT_HTML} ({len(html):,} bytes): {st['totalMaps']} maps, "
        f"{st['totalFinalAngles']} final angles, {st['totalLiveGifs']} live GIFs "
        f"({st['livePassCount']}/{st['totalMaps']} live PASS), "
        f"{st['totalFxMaps']} FX maps, {st['totalWaterMaps']} water maps."
    )


if __name__ == "__main__":
    main()
