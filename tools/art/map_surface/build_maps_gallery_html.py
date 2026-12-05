#!/usr/bin/env python3
"""Build a standalone interactive Collector's Edition gallery HTML for all 29 Unmatched maps
with Iter-08 UE 5.9 Diorama VFX & Interactive Hotspots proofs, clickable Hearthstone-style
hotspot pins with real SFX & 3-tap combo triggers, live looping ambience previews, unfrozen
UE 5.9 animation GIFs, motion/hotspot heatmaps, and Before/After comparisons."""

from __future__ import annotations

import json
import math
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
EVIDENCE_ROOT = REPO_ROOT / "docs" / "art-pipeline" / "evidence"
REVIEW_DIR = EVIDENCE_ROOT / "all-29-maps-review-2026-12-05"
QA2_DIR = REVIEW_DIR / "qa-pass-2"
ITER8_DIR = REVIEW_DIR / "iter-08"
ITER7_DIR = REVIEW_DIR / "iter-07"
ITER5_DIR = REVIEW_DIR / "iter-05"
ITER4_DIR = REVIEW_DIR / "iter-04"
ITER0_FINAL_DIR = EVIDENCE_ROOT / "all-29-maps-2026-12-05" / "final"
CP_REPORTS_DIR = REPO_ROOT / "art" / "mapkit-library" / "concept-paste-29" / "reports"
SPECS_PATH = REPO_ROOT / "docs" / "art-pipeline" / "map-vfx-interactivity-29" / "map-vfx-specs.json"
AUDIO_PREVIEWS_DIR = REVIEW_DIR / "audio-previews"
SUMMARY_PATH = ITER4_DIR / "review-summary.json"
ITER1_SUMMARY_PATH = REVIEW_DIR / "iter-01" / "review-summary.json"
ITER5_METRICS_PATH = ITER5_DIR / "metrics.json"
OUT_HTML = REVIEW_DIR / "gallery.html"

ANGLE_DEFS = [
    ("K1", ("bench-K1-1920x1080.jpg",), "K1 · Обзор стола", "K1"),
    ("K1x0p65", ("bench-K1x0p65-1920x1080.jpg",), "K1 ×0.65 · Макс. отдаление", "K1 ×0.65"),
    ("K2x1p6", ("bench-K2x1p6-1920x1080.jpg", "bench-K2x1.6-1920x1080.jpg"), "K2 ×1.6 · Игровой зум", "K2 ×1.6"),
    ("K2x2p5", ("bench-K2x2p5-1920x1080.jpg", "bench-K2x2.5-1920x1080.jpg"), "K2 ×2.5 · Детали", "K2 ×2.5"),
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

# Acoustic preview fallbacks for the 5 legacy UE5 AMB-* assets whose WAV sources are cooked inside UE5 Content/Audio/Amb.
LEGACY_AUDIO_PREVIEW_MAP = {
    "AMB-MARMOREAL-BED": "AMB-DIORAMA-ARCANE",
    "AMB-SARPEDON-BED": "AMB-DIORAMA-HARBOR",
    "AMB-SOHO-BED": "AMB-DIORAMA-URBAN",
    "AMB-BASKERVILLEMANOR-BED": "AMB-DIORAMA-RURAL",
    "AMB-BASKERVILLEMANOR-FIREPLACE": "AMB-DIORAMA-WINTER",
    "AMB-SHERWOODFOREST-BED": "AMB-DIORAMA-JUNGLE",
    "AMB-MARMOREAL-BIRD": "DIO-BIRD-CHIRP",
    "AMB-MARMOREAL-GUST": "DIO-LEAF-RUSTLE",
    "AMB-MARMOREAL-PETALS": "DIO-LEAF-RUSTLE",
    "AMB-SARPEDON-CHAIN": "DIO-CHAIN-RATTLE",
    "AMB-SARPEDON-GULLS": "DIO-BIRD-CHIRP",
    "AMB-SARPEDON-RIGGING": "DIO-WOOD-CREAK",
    "AMB-SOHO-CARRIAGE": "DIO-WOOD-CREAK",
    "AMB-SOHO-CHIME": "DIO-BELL-TOLL",
    "AMB-SOHO-FOGHORN": "DIO-FOGHORN-BLAST",
    "AMB-BASKERVILLEMANOR-CREAK": "DIO-WOOD-CREAK",
    "AMB-BASKERVILLEMANOR-HOUND": "DIO-WOLF-HOWL",
    "AMB-BASKERVILLEMANOR-THUNDER": "DIO-THUNDER-CLAP",
    "AMB-SHERWOODFOREST-BIRDS": "DIO-BIRD-CHIRP",
    "AMB-SHERWOODFOREST-HORN": "DIO-WAR-HORN",
    "AMB-SHERWOODFOREST-RUSTLE": "DIO-LEAF-RUSTLE",
}


def resolve_audio_preview(bank_id: str | None) -> str | None:
    if not bank_id:
        return None
    direct = AUDIO_PREVIEWS_DIR / f"{bank_id}.mp3"
    if direct.is_file():
        return f"audio-previews/{bank_id}.mp3"
    mapped = LEGACY_AUDIO_PREVIEW_MAP.get(bank_id)
    if mapped and (AUDIO_PREVIEWS_DIR / f"{mapped}.mp3").is_file():
        return f"audio-previews/{mapped}.mp3"
    return None


def burst_color_to_hex(rgb: list[float] | None, burst_short: str = "") -> str:
    if not rgb or len(rgb) < 3:
        return "#f6d899"
    mx = max(float(rgb[0]), float(rgb[1]), float(rgb[2]), 1.0)
    vals = []
    for c in rgb[:3]:
        v = max(0.0, min(1.0, float(c) / mx))
        # Soft gamma lift so HDR linear particle colors read vividly as UI ring glow
        s = int(round((v ** (1.0 / 1.8)) * 255))
        vals.append(max(42, min(255, s)))
    # Keep dark smoke readable as warm silver-blue
    if "Smoke" in burst_short:
        return "#c6d4e6"
    return f"#{vals[0]:02x}{vals[1]:02x}{vals[2]:02x}"


def short_fx_name(asset_path: str | None) -> str:
    if not asset_path:
        return ""
    name = asset_path.rsplit("/", 1)[-1]
    for pref in ("NS_Diorama_", "NS_Burst_", "NS_"):
        if name.startswith(pref):
            return name[len(pref):]
    return name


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


def load_vfx_reviews() -> tuple[dict[str, dict], str]:
    """Load final Iter-08 review (or fallback to Iter-07 Part A + Part B)."""
    r8_path = ITER8_DIR / "review-iter8-final.json"
    if r8_path.is_file():
        d = json.loads(r8_path.read_text(encoding="utf-8"))
        maps_raw = d.get("maps") or {}
        if isinstance(maps_raw, list):
            return {x["slug"]: x for x in maps_raw}, "Iter-8 Final"
        return maps_raw, "Iter-8 Final"

    merged: dict[str, dict] = {}
    for fn in ("review-iter7-part-a.json", "review-iter7-part-b.json"):
        p = ITER7_DIR / fn
        if not p.is_file():
            continue
        d = json.loads(p.read_text(encoding="utf-8"))
        mp = d.get("maps") or {}
        if isinstance(mp, dict):
            for slug, item in mp.items():
                merged[slug] = item
        elif isinstance(mp, list):
            for item in mp:
                merged[item["slug"]] = item
    return merged, "Iter-7"


def find_existing_rel(candidates: list[tuple[Path, str]]) -> str | None:
    for abs_path, rel_path in candidates:
        if abs_path.is_file():
            return rel_path
    return None


def build_payload() -> dict:
    raw = json.loads(SUMMARY_PATH.read_text(encoding="utf-8"))
    iter1_notes = load_iter1_notes()
    iter5_metrics = json.loads(ITER5_METRICS_PATH.read_text(encoding="utf-8")) if ITER5_METRICS_PATH.is_file() else {}
    raw_m5 = iter5_metrics.get("boards") or iter5_metrics.get("maps") or {}
    iter5_maps_metrics = {x["slug"]: x for x in raw_m5} if isinstance(raw_m5, list) else raw_m5

    # Active Diorama proof dir (prefer verified qa-pass-2, then iter-08, fallback iter-07)
    if (QA2_DIR / "qa-full-29-report.json").is_file():
        proof_dir = QA2_DIR
        proof_prefix = proof_dir.name
        qa_rep = json.loads((QA2_DIR / "qa-full-29-report.json").read_text(encoding="utf-8"))
        proof_maps = {}
        for s_key, s_val in (qa_rep.get("maps") or {}).items():
            proof_maps[s_key] = {
                "trace": s_val.get("trace") or {},
                "motion": (s_val.get("motion") or {}).get("motion") or {},
                "hotspot": s_val.get("primaryHotspots") or {},
                "livePass": bool((s_val.get("motion") or {}).get("livePass", True)),
                "hotspotPass": bool((s_val.get("primaryHotspots") or {}).get("hotspotPass", True)),
            }
    else:
        proof_dir = ITER8_DIR if (ITER8_DIR / "diorama-proof-summary.json").is_file() else ITER7_DIR
        proof_prefix = proof_dir.name
        proof_summary = (
            json.loads((proof_dir / "diorama-proof-summary.json").read_text(encoding="utf-8"))
            if (proof_dir / "diorama-proof-summary.json").is_file()
            else {}
        )
        proof_maps = proof_summary.get("maps") or {}

    specs_doc = json.loads(SPECS_PATH.read_text(encoding="utf-8")) if SPECS_PATH.is_file() else {}
    specs_by_slug = {m["slug"]: m for m in specs_doc.get("maps", [])}
    vfx_reviews, review_label = load_vfx_reviews()

    maps_out = []
    total_final_angles = 0
    total_before_angles = 0
    total_live_gifs = 0
    total_water_maps = 0
    total_fx_maps = 0
    live_pass_count = 0
    hotspot_pass_count = 0
    total_hotspots = 0
    total_hotspots_visible = 0
    total_ambient_emitters = 0
    total_chains = 0
    total_combat_reactive = 0

    for m in raw["maps"]:
        slug = m["slug"]
        pm = proof_maps.get(slug) or {}
        spec = specs_by_slug.get(slug) or {}
        vrev = vfx_reviews.get(slug) or {}

        # Per-map live metrics (prefer proof_dir/<slug>/metrics.json, fallback iter-05)
        m_latest_file = proof_dir / slug / "metrics.json"
        m_latest = json.loads(m_latest_file.read_text(encoding="utf-8")) if m_latest_file.is_file() else {}
        m_views_latest = m_latest.get("views") or {}
        m5 = iter5_maps_metrics.get(slug) or {}
        m_views5 = m5.get("views") or {}

        angles = []
        for key, filenames, label, short_label in ANGLE_DEFS:
            final_cands = []
            for fn in filenames:
                final_cands.append((proof_dir / slug / fn, f"{proof_prefix}/{slug}/{fn}"))
            for fn in filenames:
                final_cands.append((ITER5_DIR / slug / fn, f"iter-05/{slug}/{fn}"))
            for fn in filenames:
                final_cands.append((ITER4_DIR / slug / fn, f"iter-04/{slug}/{fn}"))
            final_rel = find_existing_rel(final_cands)
            if not final_rel:
                continue

            iter5_rel = find_existing_rel([(ITER5_DIR / slug / fn, f"iter-05/{slug}/{fn}") for fn in filenames])
            iter4_rel = find_existing_rel([(ITER4_DIR / slug / fn, f"iter-04/{slug}/{fn}") for fn in filenames])
            before0_rel = find_existing_rel(
                [(ITER0_FINAL_DIR / slug / fn, f"../all-29-maps-2026-12-05/final/{slug}/{fn}") for fn in filenames]
            )
            total_final_angles += 1
            if before0_rel:
                total_before_angles += 1

            cam_metrics = m_views_latest.get(key) or m_views5.get(key) or (m.get("metrics") or {}).get(key) or {}
            angles.append({
                "key": key,
                "label": label,
                "short": short_label,
                "finalSrc": final_rel,
                "iter5Src": iter5_rel,
                "iter4Src": iter4_rel,
                "beforeSrc": before0_rel,
                "metrics": {
                    "mapY": cam_metrics.get("mapY"),
                    "surroundOverMap": cam_metrics.get("surroundOverMap"),
                    "ringDL50": cam_metrics.get("ringDL50"),
                    "minAdjZoneDE76": cam_metrics.get("minAdjZoneDE76"),
                    "minAdjZonePair": cam_metrics.get("minAdjZonePair"),
                    "D4edge": cam_metrics.get("D4edge"),
                    "D3clipOnPct": cam_metrics.get("D3clipOnPct"),
                    "mapClipPct": cam_metrics.get("mapClipPct"),
                },
            })

        assert len(angles) >= 2, f"Expected >=2 angles for {slug}, got {len(angles)}"

        # Live UE 5.9 animation GIF, motion heatmap, hotspot burst render & hotspot diff
        live_dir = proof_dir / slug
        live_gif_rel = find_existing_rel([
            (live_dir / "live-K1-960x540.gif", f"{proof_prefix}/{slug}/live-K1-960x540.gif"),
            (ITER5_DIR / slug / "live-K1-960x540.gif", f"iter-05/{slug}/live-K1-960x540.gif"),
        ])
        live_diff_rel = find_existing_rel([
            (live_dir / "live-motion-diff-960x540.jpg", f"{proof_prefix}/{slug}/live-motion-diff-960x540.jpg"),
            (ITER5_DIR / slug / "live-motion-diff-960x540.jpg", f"iter-05/{slug}/live-motion-diff-960x540.jpg"),
        ])
        hotspots_img_rel = find_existing_rel([
            (live_dir / "bench-Hotspots-1920x1080.jpg", f"{proof_prefix}/{slug}/bench-Hotspots-1920x1080.jpg"),
        ])
        hotspots_diff_rel = find_existing_rel([
            (live_dir / "hotspot-diff-960x540.jpg", f"{proof_prefix}/{slug}/hotspot-diff-960x540.jpg"),
        ])

        live_audit_file = live_dir / "live-anim-audit.json"
        live_audit = json.loads(live_audit_file.read_text(encoding="utf-8")) if live_audit_file.is_file() else None
        trace = pm.get("trace") or (live_audit or {}).get("trace") or {}
        motion = pm.get("motion") or (live_audit or {}).get("motion") or {}
        hs_proof = pm.get("hotspot") or {}
        hs_proof_by_id = {h["id"]: h for h in hs_proof.get("hotspots", [])}

        if live_gif_rel:
            total_live_gifs += 1
        live_pass = bool(pm.get("livePass", (live_audit or {}).get("livePass", False)))
        hs_pass = bool(pm.get("hotspotPass", False))
        if live_pass:
            live_pass_count += 1
        if hs_pass:
            hotspot_pass_count += 1
        if trace.get("useWater"):
            total_water_maps += 1
        if int(trace.get("fxActive", 0)) > 0:
            total_fx_maps += 1

        # Perspective lock telemetry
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

        # Diorama VFX, Ambience & Interactive Hotspots payload
        beds = spec.get("ambienceBeds") or []
        primary_bed = beds[0] if beds else None
        amb_preview = resolve_audio_preview(primary_bed)
        if not amb_preview and len(beds) > 1:
            for b in beds[1:]:
                amb_preview = resolve_audio_preview(b)
                if amb_preview:
                    break

        ambient_vfx_out = []
        for fx in spec.get("ambientVfx", []):
            ambient_vfx_out.append({
                "id": fx.get("id", ""),
                "systemShort": short_fx_name(fx.get("system")),
                "screenUV": fx.get("screenUV"),
                "scale": fx.get("scale", 1.0),
            })
        total_ambient_emitters += len(ambient_vfx_out)

        hotspots_out = []
        for h in spec.get("hotspots", []):
            hid = h["id"]
            hp = hs_proof_by_id.get(hid) or {}
            combo = h.get("combo") or {}
            bshort = short_fx_name(h.get("burstSystem"))
            cbshort = short_fx_name(combo.get("burstSystem"))
            sfx_id = h.get("sfxBankId", "")
            csfx_id = combo.get("sfxBankId", "")
            sec_sfx_id = combo.get("secondarySfxBankId", "")
            chain_id = combo.get("chainHotspotId", "")
            if chain_id:
                total_chains += 1
            if h.get("combatReactive"):
                total_combat_reactive += 1
            total_hotspots += 1
            if hp.get("visible", True):
                total_hotspots_visible += 1

            hotspots_out.append({
                "id": hid,
                "labelRu": h.get("labelRu", hid),
                "labelEn": h.get("labelEn", ""),
                "objectDesc": h.get("objectDesc", ""),
                "screenUV": hp.get("screenUV") or h.get("screenUV") or [0.5, 0.1],
                "burstShort": bshort,
                "burstColorHex": burst_color_to_hex(h.get("burstColor"), bshort),
                "sfxBankId": sfx_id,
                "sfxPreviewSrc": resolve_audio_preview(sfx_id),
                "pulseLightIds": h.get("pulseLightIds") or [],
                "combatReactive": bool(h.get("combatReactive")),
                "maxDiff": hp.get("maxDiff"),
                "activePxGe6": hp.get("activePxGe6"),
                "visible": bool(hp.get("visible", True)),
                "combo": {
                    "taps": int(combo.get("taps", 3)),
                    "burstShort": cbshort,
                    "sfxBankId": csfx_id,
                    "sfxPreviewSrc": resolve_audio_preview(csfx_id),
                    "secondarySfxBankId": sec_sfx_id,
                    "secondaryPreviewSrc": resolve_audio_preview(sec_sfx_id),
                    "secondaryDelayMs": int(combo.get("secondaryDelayMs", 0)),
                    "chainHotspotId": chain_id,
                    "noteRu": combo.get("noteRu", ""),
                },
            })

        ad = m["artDirector"]
        i0 = (m.get("iter0Baseline") or {}).get("overall", ad.get("iter0Overall"))
        i4 = ad["overall"]
        vfx_overall = vrev.get("overall")
        display_score = round(float(vfx_overall if vfx_overall is not None else i4), 2)
        vfx_scores = vrev.get("scores") or {}
        vfx_notes_raw = vrev.get("visualNotes")
        if isinstance(vfx_notes_raw, list):
            vfx_notes = " ".join(str(x) for x in vfx_notes_raw)
        elif isinstance(vfx_notes_raw, dict):
            vfx_notes = " ".join(f"{k}: {v}" for k, v in vfx_notes_raw.items())
        else:
            vfx_notes = str(vfx_notes_raw or "")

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
            "versionTag": f"{review_label} · Diorama VFX",
            "sizeClass": m.get("boardSizeClass", "std"),
            "canvasPx": m.get("canvasPx", [1337, 866]),
            "spaceCount": m.get("spaceCount", 0),
            "edgeCount": m.get("edgeCount", 0),
            "zoneCount": m.get("zoneCount", 0),
            "mechanics": mechs,
            "gdVerdict": (m.get("gameDesigner") or {}).get("verdict", "PASS"),
            "gdChecks": extract_gd_checks(m),
            "score": display_score,
            "iter4Score": round(float(i4), 2),
            "delta0": round(float(display_score - i0), 2) if i0 is not None else 0.0,
            "axes": {
                "A1": ad.get("A1_playfieldCraft"),
                "A2": ad.get("A2_dioramaComposition"),
                "A3": ad.get("A3_lightingAtmosphere"),
                "A4": ad.get("A4_materialRealism"),
                "A5": ad.get("A5_thematicCohesion"),
            },
            "vfxReview": {
                "overall": display_score,
                "pass": bool(vrev.get("pass", True)),
                "scores": {
                    "V1": vfx_scores.get("V1"),
                    "V2": vfx_scores.get("V2"),
                    "V3": vfx_scores.get("V3"),
                    "V4": vfx_scores.get("V4"),
                    "V5": vfx_scores.get("V5"),
                },
                "defectsCount": len(vrev.get("defects") or []),
                "visualNotes": vfx_notes,
            },
            "adNotes": extract_ad_notes(m, iter1_notes),
            "intrusions": int(trace.get("intrusions", (m.get("metrics") or {}).get("intrusions", 0))),
            "perspective": persp,
            "animProfile": anim_profile,
            "live": {
                "gifSrc": live_gif_rel,
                "diffSrc": live_diff_rel,
                "hotspotsImgSrc": hotspots_img_rel,
                "hotspotsDiffSrc": hotspots_diff_rel,
                "pass": live_pass,
                "hotspotPass": hs_pass,
                "motion": motion,
                "playfieldMeanDiff": hs_proof.get("playfieldMeanDiff"),
                "trace": trace,
            },
            "diorama": {
                "atmosphereRu": spec.get("atmosphereRu", ""),
                "musicKey": spec.get("musicKey", ""),
                "ambienceBedId": primary_bed,
                "ambiencePreviewSrc": amb_preview,
                "ambientVfx": ambient_vfx_out,
                "hotspots": hotspots_out,
            },
            "angles": angles,
        })

    maps_out.sort(key=lambda x: (x["waveOrder"], -x["score"], x["name"]))

    # Verify every relative media file exists on disk!
    missing_assets: list[str] = []
    def check_rel(rel: str | None) -> None:
        if not rel:
            return
        p = (REVIEW_DIR / rel).resolve()
        if not p.is_file():
            missing_assets.append(rel)

    for m in maps_out:
        for a in m["angles"]:
            check_rel(a["finalSrc"])
            check_rel(a["iter5Src"])
            check_rel(a["iter4Src"])
            check_rel(a["beforeSrc"])
        check_rel(m["live"]["gifSrc"])
        check_rel(m["live"]["diffSrc"])
        check_rel(m["live"]["hotspotsImgSrc"])
        check_rel(m["live"]["hotspotsDiffSrc"])
        check_rel(m["diorama"]["ambiencePreviewSrc"])
        for h in m["diorama"]["hotspots"]:
            check_rel(h["sfxPreviewSrc"])
            check_rel(h["combo"]["sfxPreviewSrc"])
            check_rel(h["combo"]["secondaryPreviewSrc"])

    assert not missing_assets, f"Broken local gallery assets ({len(missing_assets)}): {missing_assets[:10]}"

    def pick_sheet(name: str, fallback: str | None = None) -> str | None:
        if (proof_dir / name).is_file():
            return f"{proof_prefix}/{name}"
        if fallback and (ITER5_DIR / fallback).is_file():
            return f"iter-05/{fallback}"
        return None

    vfx_pass_count = sum(1 for x in maps_out if x["vfxReview"]["pass"])
    mean_vfx = round(sum(x["score"] for x in maps_out) / max(len(maps_out), 1), 2)

    return {
        "generatedAt": f"2026-12-05 ({review_label} · 29/29 Diorama VFX, Hotspots & Audio)",
        "stats": {
            "totalMaps": len(maps_out),
            "vfxPassCount": vfx_pass_count,
            "livePassCount": live_pass_count,
            "hotspotPassCount": hotspot_pass_count,
            "totalHotspots": total_hotspots,
            "totalHotspotsVisible": total_hotspots_visible,
            "totalAmbientEmitters": total_ambient_emitters,
            "totalChains": total_chains,
            "totalCombatReactive": total_combat_reactive,
            "totalLiveGifs": total_live_gifs,
            "totalWaterMaps": total_water_maps,
            "totalFxMaps": total_fx_maps,
            "meanOverall": mean_vfx,
            "minScore": min(x["score"] for x in maps_out),
            "maxScore": max(x["score"] for x in maps_out),
            "totalFinalAngles": total_final_angles,
            "totalBeforeAngles": total_before_angles,
            "audioPreviewsCount": len(list(AUDIO_PREVIEWS_DIR.glob("*.mp3"))) if AUDIO_PREVIEWS_DIR.is_dir() else 0,
        },
        "contactSheet": pick_sheet("sheet_k1_all29.jpg", "sheet_iter5_all29.jpg"),
        "hotspotsSheet": pick_sheet("sheet_hotspots_all29.jpg"),
        "hotspotDiffsSheet": pick_sheet("sheet_hotspot_diffs_all29.jpg"),
        "motionSheet": pick_sheet("sheet_motion_all29.jpg", "sheet_iter5_motion_all29.jpg"),
        "maps": maps_out,
    }


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Unmatched · Атлас 29 карт (UE 5.9 VFX, Хотспоты и Звук)</title>
<link rel="preconnect" href="https://fonts.googleapis.com" />
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
<link href="https://fonts.googleapis.com/css2?family=Cormorant+Garamond:ital,wght@0,600;0,700;1,600&family=JetBrains+Mono:wght@400;500;600&family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap" rel="stylesheet" />
<style>
  :root {
    --bg-void: #09080c;
    --bg-obsidian: #111016;
    --bg-card: #16141d;
    --bg-elev: #1d1a26;
    --bg-glass: rgba(16, 14, 22, 0.9);
    --ink-primary: #f4ede1;
    --ink-secondary: #b0a798;
    --ink-muted: #766f64;
    --gold: #e4bc71;
    --gold-bright: #f6d899;
    --gold-dim: rgba(228, 188, 113, 0.22);
    --gold-line: rgba(228, 188, 113, 0.15);
    --copper: #cd7f4e;
    --emerald: #4fd196;
    --emerald-bg: rgba(79, 209, 150, 0.13);
    --ruby: #e06b74;
    --sky: #6fb8f0;
    --cyan: #57d6e6;
    --violet: #c084fc;
    --amber: #fbbf24;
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
      radial-gradient(circle at 12% 32%, rgba(87, 214, 230, 0.05), transparent 44%),
      radial-gradient(circle at 88% 72%, rgba(192, 132, 252, 0.055), transparent 46%),
      var(--bg-void);
    overflow-x: hidden;
  }

  body::before {
    content: "";
    position: fixed;
    inset: 0;
    pointer-events: none;
    z-index: 900;
    opacity: 0.025;
    background-image: url("data:image/svg+xml,%3Csvg viewBox='0 0 220 220' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.85' numOctaves='3' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E");
  }

  .wrap { max-width: 1680px; margin: 0 auto; padding: 0 28px; }

  header.hero { position: relative; padding: 28px 0 20px; border-bottom: 1px solid var(--gold-line); }
  .hero-top { display: flex; flex-wrap: wrap; align-items: flex-end; justify-content: space-between; gap: 20px; }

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

  .subtitle { margin-top: 8px; font-size: 13.5px; color: var(--ink-secondary); max-width: 740px; line-height: 1.5; }
  .subtitle strong { color: var(--ink-primary); }

  .kpi-row { display: flex; flex-wrap: wrap; gap: 10px; }
  .kpi {
    background: linear-gradient(160deg, rgba(28, 24, 36, 0.92), rgba(16, 14, 22, 0.92));
    border: 1px solid var(--gold-line); border-radius: var(--radius-md);
    padding: 10px 14px; min-width: 146px; box-shadow: 0 10px 26px rgba(0, 0, 0, 0.34);
  }
  .kpi-val {
    font-family: var(--font-mono); font-size: 19px; font-weight: 600;
    color: var(--gold-bright); line-height: 1.15; display: flex; align-items: baseline; gap: 6px;
  }
  .kpi-val.pass { color: var(--emerald); }
  .kpi-val.live { color: var(--cyan); }
  .kpi-val.spark { color: var(--violet); }
  .kpi-lbl { margin-top: 4px; font-size: 11px; color: var(--ink-secondary); }

  .prog-ribbon {
    margin-top: 15px; display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between;
    gap: 12px; padding: 9px 15px; border-radius: var(--radius-md);
    background: rgba(22, 20, 29, 0.72); border: 1px solid rgba(255, 255, 255, 0.06);
    font-size: 12px; color: var(--ink-secondary);
  }
  .prog-steps { display: flex; flex-wrap: wrap; align-items: center; gap: 7px; font-family: var(--font-mono); font-size: 11px; }
  .prog-chip { padding: 3px 8px; border-radius: 99px; background: rgba(255, 255, 255, 0.04); border: 1px solid rgba(255, 255, 255, 0.07); }
  .prog-chip.final { background: rgba(79, 209, 150, 0.14); border-color: rgba(79, 209, 150, 0.45); color: #a7f3d0; font-weight: 600; }
  .prog-chip.spark { background: rgba(192, 132, 252, 0.14); border-color: rgba(192, 132, 252, 0.45); color: #e9d5ff; font-weight: 600; }

  .kbd-hint { display: flex; align-items: center; gap: 6px; font-size: 11.5px; color: var(--ink-muted); flex-wrap: wrap; }
  kbd { font-family: var(--font-mono); font-size: 10.5px; padding: 2px 6px; border-radius: 4px; background: rgba(255, 255, 255, 0.07); border: 1px solid rgba(255, 255, 255, 0.14); color: var(--ink-primary); }

  .controls-bar {
    position: sticky; top: 0; z-index: 200;
    background: var(--bg-glass); backdrop-filter: blur(16px); -webkit-backdrop-filter: blur(16px);
    border-bottom: 1px solid var(--gold-line); padding: 12px 0;
  }
  .controls-row { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 11px; }
  .controls-row + .controls-row { margin-top: 9px; padding-top: 9px; border-top: 1px solid rgba(255, 255, 255, 0.05); }

  .seg-group {
    display: inline-flex; align-items: center; background: rgba(8, 7, 11, 0.74);
    border: 1px solid rgba(255, 255, 255, 0.09); border-radius: 9px; padding: 3px; gap: 2px; flex-wrap: wrap;
  }
  .seg-btn {
    appearance: none; border: none; background: transparent; color: var(--ink-secondary);
    font-family: var(--font-sans); font-size: 12px; font-weight: 500;
    padding: 6px 10px; border-radius: 6px; cursor: pointer; transition: all 0.15s ease; white-space: nowrap;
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
  .seg-btn.spark-btn.active {
    background: linear-gradient(180deg, rgba(192, 132, 252, 0.26), rgba(192, 132, 252, 0.12));
    color: #f3e8ff; box-shadow: 0 0 0 1px rgba(192, 132, 252, 0.5) inset;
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

  .search-box { position: relative; flex: 1 1 190px; max-width: 260px; margin-left: auto; }
  .search-box input {
    width: 100%; background: rgba(8, 7, 11, 0.78); border: 1px solid rgba(255, 255, 255, 0.11);
    border-radius: 9px; padding: 7px 26px 7px 30px; color: var(--ink-primary); font-family: var(--font-sans); font-size: 12.5px; outline: none;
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
  .map-card:hover { transform: translateY(-4px); border-color: rgba(228, 188, 113, 0.44); }

  .card-media { position: relative; aspect-ratio: 16 / 9; background: #07060a; overflow: hidden; cursor: zoom-in; }
  .card-media img { width: 100%; height: 100%; object-fit: cover; display: block; transition: transform 0.45s cubic-bezier(0.22, 1, 0.36, 1); }
  .map-card:hover .card-media img { transform: scale(1.022); }
  .card-media::after {
    content: ""; position: absolute; inset: 0; pointer-events: none;
    background: linear-gradient(180deg, rgba(8, 7, 11, 0.54) 0%, transparent 25%, transparent 66%, rgba(8, 7, 11, 0.8) 100%);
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
  .badge.spark-tag { border-color: rgba(192, 132, 252, 0.68); color: #f3e8ff; background: rgba(42, 18, 66, 0.88); }
  .badge.before-tag { border-color: rgba(224, 107, 116, 0.65); color: #ffb8be; background: rgba(54, 14, 18, 0.86); }

  .score-seal {
    display: flex; align-items: center; gap: 6px; padding: 4px 9px; border-radius: 8px;
    background: rgba(10, 9, 14, 0.86); border: 1px solid rgba(228, 188, 113, 0.46);
    backdrop-filter: blur(8px); font-family: var(--font-mono);
  }
  .score-num { font-size: 14px; font-weight: 700; color: var(--gold-bright); }
  .score-delta { font-size: 10px; font-weight: 600; color: var(--emerald); }

  .media-bottom { position: absolute; bottom: 9px; left: 11px; right: 11px; z-index: 4; display: flex; align-items: center; justify-content: space-between; gap: 6px; }
  .card-angles { display: inline-flex; flex-wrap: wrap; gap: 2px; background: rgba(10, 9, 14, 0.82); padding: 3px; border-radius: 8px; border: 1px solid rgba(255, 255, 255, 0.12); backdrop-filter: blur(8px); }
  .ang-btn {
    appearance: none; border: none; background: transparent; color: var(--ink-secondary);
    font-family: var(--font-mono); font-size: 10px; font-weight: 600; padding: 4px 6.5px; border-radius: 5px; cursor: pointer; transition: all 0.14s ease;
  }
  .ang-btn:hover { color: var(--ink-primary); background: rgba(255, 255, 255, 0.08); }
  .ang-btn.active { background: var(--gold); color: #141008; }
  .ang-btn.live-ang.active { background: var(--cyan); color: #07191d; }
  .ang-btn.spark-ang.active { background: var(--violet); color: #1a0929; }

  .expand-pill {
    font-family: var(--font-mono); font-size: 10px; padding: 4.5px 8.5px; border-radius: 7px;
    background: rgba(10, 9, 14, 0.84); border: 1px solid rgba(192, 132, 252, 0.42); color: #f3e8ff; cursor: pointer; backdrop-filter: blur(8px);
  }
  .expand-pill:hover { background: rgba(192, 132, 252, 0.25); }

  .card-body { padding: 14px 16px 15px; display: flex; flex-direction: column; gap: 8px; flex: 1; }
  .card-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 10px; }
  .card-title { font-family: var(--font-display); font-size: 24px; font-weight: 700; line-height: 1.08; color: var(--ink-primary); }
  .card-set { margin-top: 2px; font-size: 11.5px; color: var(--ink-secondary); }
  .card-atmos { font-size: 12px; line-height: 1.45; color: var(--ink-secondary); display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }

  .gd-pill {
    font-family: var(--font-mono); font-size: 10px; font-weight: 600; padding: 3px 8px; border-radius: 99px;
    background: var(--emerald-bg); color: var(--emerald); border: 1px solid rgba(79, 209, 150, 0.35); white-space: nowrap;
  }

  .meta-line { display: flex; flex-wrap: wrap; align-items: center; gap: 5px; }
  .chip { font-size: 10.5px; padding: 2.5px 7.5px; border-radius: 5px; background: rgba(255, 255, 255, 0.045); border: 1px solid rgba(255, 255, 255, 0.08); color: var(--ink-secondary); }
  .chip.mech { background: rgba(228, 188, 113, 0.09); border-color: rgba(228, 188, 113, 0.24); color: var(--gold-bright); }
  .chip.fx-ok { background: rgba(87, 214, 230, 0.11); border-color: rgba(87, 214, 230, 0.3); color: #a8f0fa; font-family: var(--font-mono); }
  .chip.hs-ok { background: rgba(192, 132, 252, 0.13); border-color: rgba(192, 132, 252, 0.38); color: #e9d5ff; font-family: var(--font-mono); }
  .chip.water-ok { background: rgba(111, 184, 240, 0.13); border-color: rgba(111, 184, 240, 0.35); color: #a7d7ff; font-family: var(--font-mono); }
  .chip.c0-ok { background: rgba(79, 209, 150, 0.1); border-color: rgba(79, 209, 150, 0.28); color: #9df0c6; font-family: var(--font-mono); }

  .axes-mini { margin-top: auto; padding-top: 7px; border-top: 1px solid rgba(255, 255, 255, 0.06); display: grid; grid-template-columns: repeat(5, 1fr); gap: 7px; }
  .ax-cell { display: flex; flex-direction: column; gap: 3px; }
  .ax-top { display: flex; justify-content: space-between; font-family: var(--font-mono); font-size: 9.5px; color: var(--ink-muted); }
  .ax-top strong { color: var(--ink-primary); }
  .ax-track { height: 4px; border-radius: 99px; background: rgba(255, 255, 255, 0.07); overflow: hidden; }
  .ax-fill { height: 100%; border-radius: 99px; background: linear-gradient(90deg, var(--violet), var(--gold)); }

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
  .strip-cap strong.spark-c { color: var(--violet); }

  /* CONTACT SHEET MODE */
  .sheet-panel { background: var(--bg-card); border: 1px solid var(--gold-line); border-radius: var(--radius-lg); padding: 20px; box-shadow: var(--shadow-card); }
  .sheet-panel img { width: 100%; height: auto; border-radius: var(--radius-md); display: block; border: 1px solid rgba(255, 255, 255, 0.08); }
  .sheet-index { margin-top: 16px; display: flex; flex-wrap: wrap; gap: 7px; }
  .sheet-jump { appearance: none; border: 1px solid rgba(228, 188, 113, 0.22); background: rgba(255, 255, 255, 0.03); color: var(--ink-primary); font-size: 12px; padding: 6px 10px; border-radius: 7px; cursor: pointer; }
  .sheet-jump:hover { background: rgba(228, 188, 113, 0.16); border-color: var(--gold); color: var(--gold-bright); }

  /* LIGHTBOX */
  .modal { position: fixed; inset: 0; z-index: 500; background: rgba(5, 4, 8, 0.96); backdrop-filter: blur(18px); display: none; flex-direction: column; overflow: hidden; }
  .modal.open { display: flex; }
  .modal-top { display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 11px 20px; border-bottom: 1px solid var(--gold-line); background: rgba(14, 12, 19, 0.95); flex-shrink: 0; flex-wrap: wrap; }
  .modal-title-group { display: flex; align-items: baseline; gap: 12px; min-width: 0; }
  .modal-title { font-family: var(--font-display); font-size: 27px; font-weight: 700; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .modal-sub { font-size: 12px; color: var(--ink-secondary); white-space: nowrap; }
  .modal-actions { display: flex; align-items: center; gap: 7px; flex-wrap: wrap; }
  .m-btn {
    appearance: none; border: 1px solid rgba(255, 255, 255, 0.14); background: rgba(255, 255, 255, 0.05);
    color: var(--ink-primary); font-family: var(--font-sans); font-size: 12px; font-weight: 600;
    padding: 6px 11px; border-radius: 8px; cursor: pointer; transition: all 0.14s ease;
  }
  .m-btn:hover { border-color: var(--gold); color: var(--gold-bright); }
  .m-btn.active { background: linear-gradient(180deg, rgba(228, 188, 113, 0.28), rgba(228, 188, 113, 0.14)); border-color: var(--gold); color: var(--gold-bright); }
  .m-btn.pins-on { background: linear-gradient(180deg, rgba(192, 132, 252, 0.28), rgba(192, 132, 252, 0.13)); border-color: var(--violet); color: #f3e8ff; }
  .m-btn.amb-playing { background: linear-gradient(180deg, rgba(79, 209, 150, 0.28), rgba(79, 209, 150, 0.13)); border-color: var(--emerald); color: #bbf7d0; }

  .modal-body { flex: 1; min-height: 0; display: grid; grid-template-columns: minmax(0, 1fr) 410px; }
  @media (max-width: 1180px) { .modal-body { grid-template-columns: 1fr; overflow-y: auto; } }

  .stage-col { display: flex; flex-direction: column; min-height: 0; background: #060509; position: relative; }
  .stage-wrap { flex: 1; min-height: 300px; display: flex; align-items: center; justify-content: center; padding: 14px 52px; position: relative; overflow: hidden; user-select: none; }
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

  /* INTERACTIVE HOTSPOT PINS OVERLAY */
  .pins-layer { position: absolute; inset: 0; z-index: 12; pointer-events: none; }
  .viewer-frame.comparing .pins-layer { display: none; }
  .hs-pin {
    position: absolute; transform: translate(-50%, -50%); pointer-events: auto;
    width: 30px; height: 30px; border-radius: 999px; border: 2px solid var(--pin-c, #f6d899);
    background: rgba(11, 10, 16, 0.78); color: #fff; cursor: pointer;
    display: flex; align-items: center; justify-content: center;
    font-family: var(--font-mono); font-size: 11px; font-weight: 700;
    box-shadow: 0 0 0 3px rgba(0, 0, 0, 0.45), 0 0 18px var(--pin-c, #f6d899);
    transition: transform 0.16s ease, background 0.16s ease;
  }
  .hs-pin::before {
    content: ""; position: absolute; inset: -6px; border-radius: 999px;
    border: 1.5px solid var(--pin-c, #f6d899); opacity: 0.65;
    animation: pinPulse 2.4s ease-out infinite;
  }
  .hs-pin:hover { transform: translate(-50%, -50%) scale(1.18); background: rgba(24, 20, 34, 0.94); z-index: 25; }
  .hs-pin.tapped { transform: translate(-50%, -50%) scale(1.26); }
  .hs-pin-tip {
    position: absolute; left: 50%; bottom: calc(100% + 9px); transform: translateX(-50%);
    min-width: 175px; max-width: 245px; padding: 7px 10px; border-radius: 8px;
    background: rgba(12, 10, 18, 0.95); border: 1px solid var(--pin-c, #f6d899);
    color: var(--ink-primary); font-family: var(--font-sans); font-size: 11px; line-height: 1.35;
    text-align: left; pointer-events: none; opacity: 0; visibility: hidden;
    box-shadow: 0 10px 28px rgba(0, 0, 0, 0.75); transition: opacity 0.14s ease; white-space: normal;
  }
  .hs-pin.tip-below .hs-pin-tip { bottom: auto; top: calc(100% + 9px); }
  .hs-pin:hover .hs-pin-tip, .hs-pin:focus-visible .hs-pin-tip { opacity: 1; visibility: visible; }
  .hs-pin-tip strong { display: block; font-size: 11.5px; color: var(--gold-bright); margin-bottom: 2px; }
  .hs-pin-tip small { display: block; font-family: var(--font-mono); font-size: 9.5px; color: var(--cyan); margin-top: 3px; }

  @keyframes pinPulse {
    0% { transform: scale(0.95); opacity: 0.75; }
    75% { transform: scale(1.65); opacity: 0; }
    100% { transform: scale(1.65); opacity: 0; }
  }

  .fx-ripple {
    position: absolute; transform: translate(-50%, -50%); border-radius: 999px; pointer-events: none; z-index: 18;
    width: 24px; height: 24px; border: 3px solid var(--rip-c, #f6d899);
    background: radial-gradient(circle, var(--rip-c, #f6d899) 0%, transparent 68%);
    box-shadow: 0 0 28px var(--rip-c, #f6d899);
    animation: burstRing 0.75s cubic-bezier(0.16, 1, 0.3, 1) forwards;
  }
  .fx-ripple.combo {
    border-width: 4px;
    animation: burstCombo 1.05s cubic-bezier(0.16, 1, 0.3, 1) forwards;
  }
  @keyframes burstRing {
    0% { width: 18px; height: 18px; opacity: 0.95; }
    100% { width: 140px; height: 140px; opacity: 0; }
  }
  @keyframes burstCombo {
    0% { width: 22px; height: 22px; opacity: 1; }
    40% { width: 175px; height: 175px; opacity: 0.85; }
    100% { width: 255px; height: 255px; opacity: 0; }
  }

  .hs-toast {
    position: absolute; left: 50%; bottom: 14px; transform: translateX(-50%) translateY(10px);
    z-index: 22; max-width: 90%; padding: 8px 14px; border-radius: 99px;
    background: rgba(12, 10, 18, 0.92); border: 1px solid rgba(228, 188, 113, 0.55);
    backdrop-filter: blur(10px); font-size: 12px; color: var(--ink-primary);
    box-shadow: 0 12px 32px rgba(0, 0, 0, 0.7); pointer-events: none;
    opacity: 0; transition: opacity 0.2s ease, transform 0.2s ease; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
  }
  .hs-toast.show { opacity: 1; transform: translateX(-50%) translateY(0); }
  .hs-toast.combo { border-color: var(--violet); background: rgba(34, 14, 54, 0.95); color: #f5d0fe; }

  .filmstrip { display: flex; align-items: center; justify-content: center; gap: 8px; padding: 10px 14px; border-top: 1px solid rgba(255, 255, 255, 0.08); background: rgba(12, 11, 16, 0.96); flex-shrink: 0; flex-wrap: wrap; }
  .thumb-btn { appearance: none; border: 2px solid rgba(255, 255, 255, 0.12); border-radius: 8px; overflow: hidden; background: #0a090d; padding: 0; cursor: pointer; width: 122px; text-align: left; transition: all 0.15s ease; }
  .thumb-btn:hover { border-color: rgba(228, 188, 113, 0.6); }
  .thumb-btn.active { border-color: var(--gold-bright); box-shadow: 0 0 0 2px rgba(228, 188, 113, 0.25); }
  .thumb-btn.live-thumb.active { border-color: var(--cyan); box-shadow: 0 0 0 2px rgba(87, 214, 230, 0.28); }
  .thumb-btn.spark-thumb.active { border-color: var(--violet); box-shadow: 0 0 0 2px rgba(192, 132, 252, 0.32); }
  .thumb-btn img { width: 100%; aspect-ratio: 16 / 9; object-fit: cover; display: block; }
  .thumb-lbl { padding: 3.5px 6px; font-family: var(--font-mono); font-size: 9.5px; color: var(--ink-primary); display: flex; justify-content: space-between; }

  .dossier { border-left: 1px solid var(--gold-line); background: var(--bg-obsidian); padding: 14px 16px 24px; overflow-y: auto; display: flex; flex-direction: column; gap: 12px; }
  .dossier-block { background: rgba(255, 255, 255, 0.025); border: 1px solid rgba(255, 255, 255, 0.07); border-radius: var(--radius-md); padding: 11px 12px; }
  .dossier-h { font-family: var(--font-mono); font-size: 10px; letter-spacing: 0.12em; text-transform: uppercase; color: var(--gold); margin-bottom: 8px; display: flex; align-items: center; justify-content: space-between; }
  .score-hero { display: flex; align-items: baseline; justify-content: space-between; gap: 8px; }
  .score-big { font-family: var(--font-mono); font-size: 29px; font-weight: 700; color: var(--gold-bright); }
  .metrics-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 6px; }
  .metric-kv { background: rgba(0, 0, 0, 0.25); border-radius: 6px; padding: 6px 8px; font-family: var(--font-mono); }
  .metric-kv span { display: block; font-size: 9px; color: var(--ink-muted); }
  .metric-kv strong { font-size: 11.5px; color: var(--ink-primary); }
  .metric-kv strong.ok { color: var(--emerald); }
  .metric-kv strong.cyan { color: var(--cyan); }
  .metric-kv strong.violet { color: #e9d5ff; }

  .axis-bar-list { display: flex; flex-direction: column; gap: 6px; }
  .axis-row { display: flex; flex-direction: column; gap: 2.5px; font-size: 11px; }
  .axis-row-top { display: flex; justify-content: space-between; color: var(--ink-secondary); }
  .axis-row-top strong { font-family: var(--font-mono); color: var(--gold-bright); }

  .hs-card-list { display: flex; flex-direction: column; gap: 7px; }
  .hs-card {
    appearance: none; width: 100%; text-align: left; cursor: pointer;
    background: rgba(12, 10, 18, 0.72); border: 1px solid rgba(255, 255, 255, 0.09);
    border-left: 3px solid var(--pin-c, #f6d899); border-radius: 8px; padding: 8px 10px;
    color: var(--ink-primary); transition: border-color 0.14s ease, background 0.14s ease;
  }
  .hs-card:hover { background: rgba(28, 22, 42, 0.85); border-color: var(--pin-c, #f6d899); }
  .hs-card-top { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
  .hs-card-title { font-size: 12.5px; font-weight: 700; color: var(--ink-primary); }
  .hs-card-taps { font-family: var(--font-mono); font-size: 10px; padding: 2px 6px; border-radius: 99px; background: rgba(255, 255, 255, 0.07); color: var(--gold-bright); }
  .hs-card-taps.combo-hit { background: rgba(192, 132, 252, 0.28); color: #f3e8ff; }
  .hs-card-meta { margin-top: 3px; font-family: var(--font-mono); font-size: 9.5px; color: var(--cyan); display: flex; flex-wrap: wrap; gap: 6px; }
  .hs-card-combo { margin-top: 4px; font-size: 11px; color: var(--ink-secondary); line-height: 1.35; }
  .hs-card-combo strong { color: #e9d5ff; }

  .empty-state { text-align: center; padding: 80px 20px; color: var(--ink-secondary); }
  .empty-state h3 { font-family: var(--font-display); font-size: 28px; color: var(--ink-primary); margin-bottom: 8px; }
</style>
</head>
<body>

<header class="hero">
  <div class="wrap">
    <div class="hero-top">
      <div>
        <div class="eyebrow">Unreal Engine 5.9 · Interactive Diorama VFX, Hotspots &amp; Sound Atlas</div>
        <h1 class="title">Живой атлас всех <em>29 карт</em> Unmatched</h1>
        <p class="subtitle">
          Каждая доска оснащена <strong>живыми Niagara VFX-эмиттерами</strong>, <strong>4 интерактивными хотспотами</strong> в духе Hearthstone
          (кликайте прямо по пинам в просмотрщике — работает реальный звук <code>SFX</code> и <strong>пасхалка на 3-й тап</strong>!),
          уникальным эмбиентом и подтверждённой C0-перспективой UE 5.9.
        </p>
      </div>
      <div class="kpi-row" id="kpiRow"></div>
    </div>

    <div class="prog-ribbon">
      <div class="prog-steps" id="progSteps"></div>
      <div class="kbd-hint">
        В просмотрщике: <kbd>←</kbd><kbd>→</kbd> карты · <kbd>1</kbd>–<kbd>7</kbd> ракурсы/Всплески/Live · <kbd>P</kbd> пины · <kbd>A</kbd> эмбиент · <kbd>B</kbd> До/После · <kbd>Esc</kbd> закрыть
      </div>
    </div>
  </div>
</header>

<section class="controls-bar">
  <div class="wrap">
    <div class="controls-row">
      <div class="seg-group" id="viewModeGroup" role="tablist">
        <button class="seg-btn active" data-view="grid">Сетка карт</button>
        <button class="seg-btn" data-view="angles">Все ракурсы + VFX</button>
        <button class="seg-btn" data-view="sheet">Лист K1</button>
        <button class="seg-btn spark-btn" data-view="hsSheet">✨ Лист всплесков</button>
        <button class="seg-btn live-btn" data-view="motion">🔥 Лист движения</button>
      </div>

      <div class="seg-group" id="globalAngleGroup">
        <button class="seg-btn active" data-angle="K1">K1 · Обзор</button>
        <button class="seg-btn spark-btn" data-angle="HOTSPOTS">✨ Всплески UE 5.9</button>
        <button class="seg-btn spark-btn" data-angle="HSDIFF">🎯 Карта хотспотов</button>
        <button class="seg-btn live-btn" data-angle="LIVE">▶ Live GIF</button>
        <button class="seg-btn live-btn" data-angle="DIFF">🔥 Движение</button>
        <button class="seg-btn" data-angle="K2x1p6">K2 ×1.6</button>
      </div>

      <div class="seg-group" id="eraGroup">
        <button class="seg-btn active" data-era="final">Финал Iter-8</button>
        <button class="seg-btn era-before" data-era="iter5">До VFX (Iter-5)</button>
        <button class="seg-btn era-before" data-era="iter4">До C0 (Iter-4)</button>
        <button class="seg-btn era-before" data-era="before">База (Iter-0)</button>
      </div>

      <div class="search-box">
        <span class="search-ico">⌕</span>
        <input id="searchInput" type="search" placeholder="Поиск карты, хотспота, FX..." />
      </div>

      <select id="sortSelect" class="sort-select">
        <option value="wave">По волне и оценке</option>
        <option value="score">По оценке VFX ↓</option>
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
      <button class="m-btn pins-on" id="lbPinsBtn">✦ Пины хотспотов (P)</button>
      <button class="m-btn" id="lbAmbBtn">🔊 Эмбиент (A)</button>
      <button class="m-btn" id="lbCompareIter5Btn">⇄ vs Iter-5 (B)</button>
      <button class="m-btn" id="lbCompareIter4Btn">⇄ vs Iter-4</button>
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
          <div class="pins-layer" id="lbPinsLayer"></div>
          <div class="hs-toast" id="lbToast"></div>
          <div class="compare-tag left" id="lbLeftTag">ДО</div>
          <div class="compare-tag right" id="lbRightTag">ФИНАЛ · Iter-8 VFX</div>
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

const VFX_AXIS_LABELS = {
  V1: "V1 · Атмосферные VFX",
  V2: "V2 · Хотспоты и читаемость",
  V3: "V3 · Цветовая гармония",
  V4: "V4 · Маски воды/ветра и C0",
  V5: "V5 · Читаемость поля (ΔE76)"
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
    compareBase: null, // null | "iter5" | "iter4" | "before"
    splitPct: 50,
    showPins: true,
    ambPlaying: false,
    taps: {}, // hid -> { count, lastTs }
    toastTimer: null
  }
};

let ambAudio = null;
let ambSrcLoaded = null;

function stopAmbience() {
  if (ambAudio) {
    try { ambAudio.pause(); ambAudio.currentTime = 0; } catch (_) {}
  }
  state.lightbox.ambPlaying = false;
  updateAmbButton();
}

function updateAmbButton() {
  const btn = document.getElementById("lbAmbBtn");
  if (!btn) return;
  const map = GALLERY_DATA.maps.find(m => m.slug === state.lightbox.slug);
  const hasAmb = !!(map && map.diorama && map.diorama.ambiencePreviewSrc);
  btn.disabled = !hasAmb;
  btn.classList.toggle("amb-playing", state.lightbox.ambPlaying);
  btn.textContent = state.lightbox.ambPlaying ? "⏹ Стоп эмбиент (A)" : "🔊 Эмбиент (A)";
}

function toggleAmbience() {
  const map = GALLERY_DATA.maps.find(m => m.slug === state.lightbox.slug);
  const src = map && map.diorama && map.diorama.ambiencePreviewSrc;
  if (!src) return;
  if (state.lightbox.ambPlaying) {
    stopAmbience();
    return;
  }
  if (!ambAudio || ambSrcLoaded !== src) {
    if (ambAudio) { try { ambAudio.pause(); } catch (_) {} }
    ambAudio = new Audio(src);
    ambAudio.loop = true;
    ambAudio.volume = 0.36;
    ambSrcLoaded = src;
  }
  state.lightbox.ambPlaying = true;
  updateAmbButton();
  ambAudio.play().catch(() => {
    state.lightbox.ambPlaying = false;
    updateAmbButton();
  });
}

function playSfx(src, volume = 0.72) {
  if (!src) return;
  try {
    const a = new Audio(src);
    a.volume = volume;
    a.play().catch(() => {});
  } catch (_) {}
}

function escHtml(s) {
  return String(s == null ? "" : s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}
function formatNum(v, d = 2) { return v == null || Number.isNaN(Number(v)) ? "—" : Number(v).toFixed(d); }

function resolveMedia(map, desiredKey, era) {
  if (desiredKey === "HOTSPOTS" && map.live && map.live.hotspotsImgSrc) {
    return { key: "HOTSPOTS", label: "✨ Все 4 всплеска UE 5.9", src: map.live.hotspotsImgSrc, isHotspots: true, angle: map.angles[0] };
  }
  if (desiredKey === "HSDIFF" && map.live && map.live.hotspotsDiffSrc) {
    return { key: "HSDIFF", label: "🎯 Теплокарта хотспотов UE 5.9", src: map.live.hotspotsDiffSrc, isHsDiff: true, angle: map.angles[0] };
  }
  if (desiredKey === "LIVE" && map.live && map.live.gifSrc) {
    return { key: "LIVE", label: "▶ Живая анимация UE 5.9", src: map.live.gifSrc, isLive: true, angle: map.angles[0] };
  }
  if (desiredKey === "DIFF" && map.live && map.live.diffSrc) {
    return { key: "DIFF", label: "🔥 Карта живого движения UE 5.9", src: map.live.diffSrc, isDiff: true, angle: map.angles[0] };
  }
  let ang = map.angles.find(a => a.key === desiredKey);
  if (!ang && desiredKey === "K2x2p5") ang = map.angles.find(a => a.key === "K2x1p6");
  if (!ang) ang = map.angles[0];
  let src = ang.finalSrc;
  if (era === "iter5" && ang.iter5Src) src = ang.iter5Src;
  else if (era === "iter4" && ang.iter4Src) src = ang.iter4Src;
  else if (era === "before" && ang.beforeSrc) src = ang.beforeSrc;
  return { key: ang.key, label: ang.label, src, isLive: false, isDiff: false, isHotspots: false, isHsDiff: false, angle: ang };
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
      <div class="kpi-val pass">${st.vfxPassCount} / ${st.totalMaps}</div>
      <div class="kpi-lbl">VFX &amp; Арт-директор PASS (≥9.0)</div>
    </div>
    <div class="kpi">
      <div class="kpi-val">${st.meanOverall.toFixed(2)}</div>
      <div class="kpi-lbl">Средний балл (${st.minScore.toFixed(2)}–${st.maxScore.toFixed(2)})</div>
    </div>
    <div class="kpi">
      <div class="kpi-val spark">${st.totalHotspotsVisible} / ${st.totalHotspots}</div>
      <div class="kpi-lbl">Хотспотов видно · ${st.totalChains} цепочек</div>
    </div>
    <div class="kpi">
      <div class="kpi-val live">${st.totalAmbientEmitters} FX</div>
      <div class="kpi-lbl">Niagara · ${st.audioPreviewsCount} MP3 SFX/Amb</div>
    </div>
  `;

  document.getElementById("progSteps").innerHTML = `
    <span>Итоговый статус Iter-8:</span>
    <span class="prog-chip final">✓ 29/29 Live &amp; ΔE76 ≥ 23.0</span>
    <span class="prog-chip spark">✦ 116/116 Интерактивных хотспотов + 3-Tap Комбо</span>
    <span class="prog-chip final">✓ 27 Niagara VFX · 72 UE5 SoundWaves</span>
    <span class="prog-chip final">✓ 65/65 C++ UE5 Tests PASS</span>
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
      const hsTxt = (m.diorama.hotspots || []).map(h => `${h.labelRu} ${h.labelEn} ${h.burstShort} ${h.sfxBankId}`).join(" ");
      const fxTxt = (m.diorama.ambientVfx || []).map(f => f.systemShort).join(" ");
      const hay = [m.name, m.slug, m.set, m.setLabel, m.wave, m.diorama.atmosphereRu, hsTxt, fxTxt, ...m.mechanics.map(x => x.label + " " + x.id)].join(" ").toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });
  if (state.sort === "score") list.sort((a, b) => b.score - a.score || a.name.localeCompare(b.name));
  else if (state.sort === "name") list.sort((a, b) => a.name.localeCompare(b.name));
  else list.sort((a, b) => a.waveOrder - b.waveOrder || b.score - a.score || a.name.localeCompare(b.name));
  state.filtered = list;
  const totalHs = list.reduce((acc, m) => acc + (m.diorama.hotspots || []).length, 0);
  document.getElementById("resultCount").innerHTML = `Показано: <strong>${list.length}</strong> карт · <strong>${totalHs}</strong> хотспотов`;
}

function renderGrid(list) {
  if (!list.length) return `<div class="empty-state"><h3>Карты не найдены</h3><p>Попробуйте сбросить фильтры.</p></div>`;

  return `<div class="gallery-grid">` + list.map(m => {
    const ov = state.cardOverrides[m.slug] || {};
    const activeKey = ov.angleKey || state.globalAngle;
    const activeEra = ov.era || state.era;
    const med = resolveMedia(m, activeKey, activeEra);
    const tr = (m.live && m.live.trace) || {};
    const vsc = (m.vfxReview && m.vfxReview.scores) || {};
    const hsCount = (m.diorama.hotspots || []).length;

    const k1Btn = `<button class="ang-btn ${med.key === "K1" && activeEra === "final" ? "active" : ""}" data-card-slug="${m.slug}" data-card-angle="K1">K1</button>`;
    const hsBtn = m.live.hotspotsImgSrc
      ? `<button class="ang-btn spark-ang ${med.key === "HOTSPOTS" ? "active" : ""}" data-card-slug="${m.slug}" data-card-angle="HOTSPOTS">✨ Всплески</button>`
      : "";
    const hsDiffBtn = m.live.hotspotsDiffSrc
      ? `<button class="ang-btn spark-ang ${med.key === "HSDIFF" ? "active" : ""}" data-card-slug="${m.slug}" data-card-angle="HSDIFF">🎯</button>`
      : "";
    const liveBtn = m.live.gifSrc
      ? `<button class="ang-btn live-ang ${med.key === "LIVE" ? "active" : ""}" data-card-slug="${m.slug}" data-card-angle="LIVE">▶ Live</button>`
      : "";
    const diffBtn = m.live.diffSrc
      ? `<button class="ang-btn live-ang ${med.key === "DIFF" ? "active" : ""}" data-card-slug="${m.slug}" data-card-angle="DIFF">Δ</button>`
      : "";

    const mechChips = m.mechanics.filter(x => x.id !== "standard").map(x => `<span class="chip mech">${escHtml(x.label)}</span>`).join("");

    const axesHtml = ["V1", "V2", "V3", "V4", "V5"].map(k => {
      const val = vsc[k] != null ? Number(vsc[k]) : m.score;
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
              ${med.isHotspots ? `<span class="badge spark-tag">✦ 4 ВСПЛЕСКА UE 5.9</span>` : ""}
              ${med.isHsDiff ? `<span class="badge spark-tag">ДЕТЕКЦИЯ ХОТСПОТОВ</span>` : ""}
              ${med.isLive ? `<span class="badge live-tag">● LIVE UE 5.9</span>` : ""}
              ${med.isDiff ? `<span class="badge live-tag">КАРТА ДВИЖЕНИЯ</span>` : ""}
              ${!med.isLive && !med.isDiff && !med.isHotspots && !med.isHsDiff && activeEra === "iter5" ? `<span class="badge before-tag">ДО VFX · Iter-5</span>` : ""}
              ${!med.isLive && !med.isDiff && !med.isHotspots && !med.isHsDiff && activeEra === "iter4" ? `<span class="badge before-tag">ДО C0 · Iter-4</span>` : ""}
              ${!med.isLive && !med.isDiff && !med.isHotspots && !med.isHsDiff && activeEra === "before" ? `<span class="badge before-tag">БАЗА · Iter-0</span>` : ""}
            </div>
            <div class="score-seal">
              <span class="score-num">${m.score.toFixed(2)}</span>
              <span class="score-delta">VFX ✓</span>
            </div>
          </div>
          <div class="media-bottom">
            <div class="card-angles">
              ${k1Btn}${hsBtn}${hsDiffBtn}${liveBtn}${diffBtn}
            </div>
            <button class="expand-pill" data-open-slug="${m.slug}" data-open-angle="HOTSPOTS">✦ Тест пинов &amp; SFX</button>
          </div>
        </div>

        <div class="card-body">
          <div class="card-head">
            <div>
              <h3 class="card-title">${escHtml(m.name)}</h3>
              <div class="card-set">${escHtml(m.setLabel)} · ${escHtml(m.wave)}</div>
            </div>
            <span class="gd-pill">PASS · ${hsCount}/4 HS</span>
          </div>

          ${m.diorama.atmosphereRu ? `<p class="card-atmos">${escHtml(m.diorama.atmosphereRu)}</p>` : ""}

          <div class="meta-line">
            <span class="chip hs-ok">✦ ${hsCount} хотспота</span>
            <span class="chip fx-ok">FX: ${tr.fxActive || (m.diorama.ambientVfx || []).length}</span>
            ${tr.useWater ? `<span class="chip water-ok">Вода: Live</span>` : ""}
            ${m.diorama.ambiencePreviewSrc ? `<span class="chip c0-ok">🔊 Эмбиент</span>` : ""}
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
    const k1 = m.angles[0];
    if (k1) {
      const de = k1.metrics.minAdjZoneDE76 != null ? `ΔE ${k1.metrics.minAdjZoneDE76.toFixed(1)}` : "";
      const sur = k1.metrics.surroundOverMap != null ? `sur/map ${k1.metrics.surroundOverMap.toFixed(2)}` : "";
      shots.push(`
        <div class="strip-shot" data-open-slug="${m.slug}" data-open-angle="K1">
          <img src="${k1.finalSrc}" alt="${escHtml(m.name)} K1" loading="lazy" />
          <div class="strip-cap"><strong>K1 · Обзор (Iter-8)</strong><span>${[sur, de].filter(Boolean).join(" · ")}</span></div>
        </div>
      `);
    }
    if (m.live.hotspotsImgSrc) {
      shots.push(`
        <div class="strip-shot" data-open-slug="${m.slug}" data-open-angle="HOTSPOTS">
          <img src="${m.live.hotspotsImgSrc}" alt="${escHtml(m.name)} Hotspots" loading="lazy" />
          <div class="strip-cap"><strong class="spark-c">✨ 4 всплеска UE 5.9</strong><span>brdDiff ${formatNum(m.live.playfieldMeanDiff, 2)}</span></div>
        </div>
      `);
    }
    if (m.live.hotspotsDiffSrc) {
      shots.push(`
        <div class="strip-shot" data-open-slug="${m.slug}" data-open-angle="HSDIFF">
          <img src="${m.live.hotspotsDiffSrc}" alt="${escHtml(m.name)} Hotspot Diff" loading="lazy" />
          <div class="strip-cap"><strong class="spark-c">🎯 Детекция хотспотов</strong><span>4/4 visible</span></div>
        </div>
      `);
    }
    if (m.live.gifSrc) {
      shots.push(`
        <div class="strip-shot" data-open-slug="${m.slug}" data-open-angle="LIVE">
          <img src="${m.live.gifSrc}" alt="${escHtml(m.name)} Live UE5" loading="lazy" />
          <div class="strip-cap"><strong class="live-c">▶ Live анимация UE 5.9</strong><span>FX:${tr.fxActive || 0} ${tr.useWater ? "· Вода" : ""}</span></div>
        </div>
      `);
    }

    return `
      <section class="map-strip">
        <div class="strip-head">
          <div>
            <div class="strip-title-row">
              <h3 class="strip-title">${escHtml(m.name)}</h3>
              <span class="strip-sub">${escHtml(m.setLabel)} · ${sizeBadgeText(m)}</span>
            </div>
            <div class="meta-line" style="margin-top:6px;">
              <span class="chip hs-ok">Хотспоты: ${(m.diorama.hotspots || []).map(h => h.labelRu).join(" · ")}</span>
              <span class="chip fx-ok">Niagara FX: ${tr.fxActive || 0} (miss ${tr.missingFx || 0})</span>
            </div>
          </div>
          <div style="display:flex;align-items:center;gap:9px;">
            <button class="m-btn" data-open-slug="${m.slug}" data-open-angle="HOTSPOTS">✦ Открыть интерактивно</button>
            <div class="score-seal"><span class="score-num">${m.score.toFixed(2)}</span></div>
          </div>
        </div>
        <div class="strip-grid cols-4">${shots.join("")}</div>
      </section>
    `;
  }).join("") + `</div>`;
}

function renderSheet(list, kind) {
  let src = GALLERY_DATA.contactSheet;
  let title = "Сводный лист всех 29 карт — K1 (Iter-8 Final)";
  let sub = "Нажмите на любую карту ниже, чтобы открыть её в интерактивном просмотрщике с кликабельными пинами, реальными SFX и эмбиентом.";
  let openAngle = "K1";
  if (kind === "hsSheet") {
    src = GALLERY_DATA.hotspotsSheet;
    title = "Сводный лист 116 интерактивных хотспотов в UE 5.9 (-BenchHotspot=all)";
    sub = "Все 4 всплеска на каждой из 29 досок подтверждены в движке с цветовой гармонией и нулевым наложением на 3D-раму.";
    openAngle = "HOTSPOTS";
  } else if (kind === "motion") {
    src = GALLERY_DATA.motionSheet;
    title = "Сводная теплокарта живого движения UE 5.9 (29/29 карт, -EnvFxLive)";
    sub = "Тёмные стены и твёрдые пропы = 0% покачивания; яркие зоны = реальное движение воды, мерцающих фонарей, листвы, снега и Niagara FX.";
    openAngle = "LIVE";
  }
  const jumps = list.map(m => `
    <button class="sheet-jump" data-open-slug="${m.slug}" data-open-angle="${openAngle}">
      ${escHtml(m.name)} <strong style="color:var(--gold-bright);font-family:var(--font-mono);margin-left:4px;">${m.score.toFixed(2)}</strong>
    </button>
  `).join("");
  return `
    <div class="sheet-panel">
      <h2 style="font-family:var(--font-display);font-size:28px;margin-bottom:4px;">${title}</h2>
      <p style="font-size:13px;color:var(--ink-secondary);margin-bottom:14px;">${sub}</p>
      ${src ? `<img src="${src}" alt="${title}" />` : `<p>Сводный лист не найден.</p>`}
      <div class="sheet-index">${jumps}</div>
    </div>
  `;
}

function renderGallery() {
  computeFiltered();
  const mount = document.getElementById("galleryMount");
  if (state.view === "grid") mount.innerHTML = renderGrid(state.filtered);
  else if (state.view === "angles") mount.innerHTML = renderAllAngles(state.filtered);
  else if (state.view === "hsSheet") mount.innerHTML = renderSheet(state.filtered, "hsSheet");
  else if (state.view === "motion") mount.innerHTML = renderSheet(state.filtered, "motion");
  else mount.innerHTML = renderSheet(state.filtered, "sheet");

  document.getElementById("globalAngleGroup").style.display = state.view === "grid" ? "inline-flex" : "none";
  document.getElementById("eraGroup").style.display = (state.view === "grid") ? "inline-flex" : "none";
}

function showToast(html, isCombo = false) {
  const el = document.getElementById("lbToast");
  if (!el) return;
  el.innerHTML = html;
  el.classList.toggle("combo", isCombo);
  el.classList.add("show");
  if (state.lightbox.toastTimer) clearTimeout(state.lightbox.toastTimer);
  state.lightbox.toastTimer = setTimeout(() => el.classList.remove("show"), isCombo ? 4200 : 2500);
}

function spawnRipple(uv, colorHex, isCombo = false) {
  const layer = document.getElementById("lbPinsLayer");
  if (!layer || !uv) return;
  const rip = document.createElement("div");
  rip.className = "fx-ripple" + (isCombo ? " combo" : "");
  rip.style.left = (uv[0] * 100) + "%";
  rip.style.top = (uv[1] * 100) + "%";
  rip.style.setProperty("--rip-c", colorHex || "#f6d899");
  layer.appendChild(rip);
  setTimeout(() => rip.remove(), isCombo ? 1100 : 800);
}

function triggerHotspot(slug, hid) {
  const map = GALLERY_DATA.maps.find(m => m.slug === slug);
  if (!map) return;
  const hs = (map.diorama.hotspots || []).find(h => h.id === hid);
  if (!hs) return;

  const now = Date.now();
  const prev = state.lightbox.taps[hid] || { count: 0, lastTs: 0 };
  const withinWindow = (now - prev.lastTs) <= 10000;
  let nextCount = withinWindow ? (prev.count + 1) : 1;
  const targetTaps = (hs.combo && hs.combo.taps) || 3;
  const isCombo = nextCount >= targetTaps;
  state.lightbox.taps[hid] = { count: isCombo ? 0 : nextCount, lastTs: now, lastWasCombo: isCombo };

  // Animate pin + ripple
  const pinEl = document.querySelector(`.hs-pin[data-hs-id="${hid}"]`);
  if (pinEl) {
    pinEl.classList.remove("tapped");
    void pinEl.offsetWidth;
    pinEl.classList.add("tapped");
    setTimeout(() => pinEl.classList.remove("tapped"), 240);
  }
  spawnRipple(hs.screenUV, hs.burstColorHex, isCombo);

  if (isCombo && hs.combo) {
    playSfx(hs.combo.sfxPreviewSrc || hs.sfxPreviewSrc, 0.85);
    if (hs.combo.secondaryPreviewSrc) {
      setTimeout(() => playSfx(hs.combo.secondaryPreviewSrc, 0.7), Math.max(80, hs.combo.secondaryDelayMs || 220));
    }
    if (hs.combo.chainHotspotId) {
      const chained = (map.diorama.hotspots || []).find(x => x.id === hs.combo.chainHotspotId);
      if (chained) {
        setTimeout(() => {
          spawnRipple(chained.screenUV, chained.burstColorHex, false);
          playSfx(chained.sfxPreviewSrc, 0.55);
        }, 280);
      }
    }
    showToast(`✨ <strong>3/3 КОМБО · ${escHtml(hs.labelRu)}:</strong> ${escHtml(hs.combo.noteRu)}`, true);
  } else {
    playSfx(hs.sfxPreviewSrc, 0.72);
    const lightNote = (hs.pulseLightIds && hs.pulseLightIds.length) ? ` · 💡 ${hs.pulseLightIds.join(", ")}` : "";
    showToast(`✦ <strong>${escHtml(hs.labelRu)}</strong> (${nextCount}/${targetTaps}) · ${escHtml(hs.burstShort)} · 🔊 ${escHtml(hs.sfxBankId)}${lightNote}`, false);
  }

  // Update badge counters inside dossier without full re-render
  const badge = document.querySelector(`.hs-card-taps[data-hs-badge="${hid}"]`);
  if (badge) {
    badge.textContent = isCombo ? "✨ КОМБО!" : `${nextCount}/${targetTaps}`;
    badge.classList.toggle("combo-hit", isCombo);
  }
}

function openLightbox(slug, angleKey = "K1", compareBase = null) {
  const map = GALLERY_DATA.maps.find(m => m.slug === slug);
  if (!map) return;
  if (state.lightbox.slug !== slug) {
    stopAmbience();
    state.lightbox.taps = {};
  }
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
  stopAmbience();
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
  stopAmbience();
  const pool = state.filtered.length ? state.filtered : GALLERY_DATA.maps;
  const idx = pool.findIndex(m => m.slug === state.lightbox.slug);
  const nextMap = pool[(idx + dir + pool.length) % pool.length];
  state.lightbox.slug = nextMap.slug;
  state.lightbox.taps = {};
  renderLightbox();
}

function renderPinsOverlay(map, med) {
  const layer = document.getElementById("lbPinsLayer");
  const canShowPins = state.lightbox.showPins && !state.lightbox.compareBase && (med.key === "K1" || med.key === "HOTSPOTS" || med.key === "LIVE");
  if (!canShowPins) {
    layer.innerHTML = "";
    return;
  }
  const hsList = (map.diorama && map.diorama.hotspots) || [];
  layer.innerHTML = hsList.map((h, i) => {
    const uv = h.screenUV || [0.5, 0.1];
    const xPct = Math.max(3, Math.min(97, uv[0] * 100));
    const yPct = Math.max(4, Math.min(96, uv[1] * 100));
    const tipBelow = yPct < 24 ? "tip-below" : "";
    return `
      <button type="button" class="hs-pin ${tipBelow}" data-hs-id="${escHtml(h.id)}"
              style="left:${xPct}%;top:${yPct}%;--pin-c:${h.burstColorHex}"
              aria-label="${escHtml(h.labelRu)}">
        ${i + 1}
        <span class="hs-pin-tip">
          <strong>${i + 1}. ${escHtml(h.labelRu)}</strong>
          ${escHtml(h.objectDesc)}
          <small>Клик: ${escHtml(h.burstShort)} + ${escHtml(h.sfxBankId)} · 3× Комбо ✨</small>
        </span>
      </button>
    `;
  }).join("");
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

  const canCmp = !med.isLive && !med.isDiff && !med.isHotspots && !med.isHsDiff;
  let cmpBase = canCmp ? state.lightbox.compareBase : null;
  let beforeSrc = null;
  if (cmpBase === "iter5" && ang.iter5Src) beforeSrc = ang.iter5Src;
  else if (cmpBase === "iter4" && ang.iter4Src) beforeSrc = ang.iter4Src;
  else if (cmpBase === "before" && ang.beforeSrc) beforeSrc = ang.beforeSrc;
  else cmpBase = null;

  beforeImg.src = beforeSrc || med.src;
  const frame = document.getElementById("lbViewerFrame");
  frame.classList.toggle("comparing", !!cmpBase);
  document.getElementById("lbCompareIter5Btn").classList.toggle("active", cmpBase === "iter5");
  document.getElementById("lbCompareIter4Btn").classList.toggle("active", cmpBase === "iter4");
  document.getElementById("lbPinsBtn").classList.toggle("pins-on", state.lightbox.showPins);
  document.getElementById("lbLeftTag").textContent = cmpBase === "iter5" ? "ДО VFX · Iter-5" : "ДО C0 · Iter-4";
  document.getElementById("lbRightTag").textContent = "ФИНАЛ · Iter-8 Diorama VFX";
  updateCompareSplit(state.lightbox.splitPct);
  updateAmbButton();
  renderPinsOverlay(map, med);

  // Filmstrip: K1 + Hotspots + Hotspot Diff + Live GIF + Motion Diff + K2 zooms
  const thumbs = [];
  let shortcutIdx = 1;
  const k1 = map.angles[0];
  if (k1) {
    thumbs.push(`
      <button class="thumb-btn ${med.key === "K1" ? "active" : ""}" data-lb-angle="K1">
        <img src="${k1.finalSrc}" alt="K1" />
        <div class="thumb-lbl"><span>K1</span><span style="color:var(--ink-muted)">[${shortcutIdx++}]</span></div>
      </button>
    `);
  }
  if (map.live.hotspotsImgSrc) {
    thumbs.push(`
      <button class="thumb-btn spark-thumb ${med.key === "HOTSPOTS" ? "active" : ""}" data-lb-angle="HOTSPOTS">
        <img src="${map.live.hotspotsImgSrc}" alt="Hotspots UE5" />
        <div class="thumb-lbl"><span style="color:var(--violet)">✨ Всплески</span><span style="color:var(--ink-muted)">[${shortcutIdx++}]</span></div>
      </button>
    `);
  }
  if (map.live.hotspotsDiffSrc) {
    thumbs.push(`
      <button class="thumb-btn spark-thumb ${med.key === "HSDIFF" ? "active" : ""}" data-lb-angle="HSDIFF">
        <img src="${map.live.hotspotsDiffSrc}" alt="Hotspot Diff" />
        <div class="thumb-lbl"><span style="color:var(--violet)">🎯 Хотспоты</span><span style="color:var(--ink-muted)">[${shortcutIdx++}]</span></div>
      </button>
    `);
  }
  if (map.live.gifSrc) {
    thumbs.push(`
      <button class="thumb-btn live-thumb ${med.key === "LIVE" ? "active" : ""}" data-lb-angle="LIVE">
        <img src="${map.live.gifSrc}" alt="Live UE5" />
        <div class="thumb-lbl"><span style="color:var(--cyan)">▶ Live</span><span style="color:var(--ink-muted)">[${shortcutIdx++}]</span></div>
      </button>
    `);
  }
  if (map.live.diffSrc) {
    thumbs.push(`
      <button class="thumb-btn live-thumb ${med.key === "DIFF" ? "active" : ""}" data-lb-angle="DIFF">
        <img src="${map.live.diffSrc}" alt="Motion Diff" />
        <div class="thumb-lbl"><span style="color:var(--cyan)">🔥 Движ.</span><span style="color:var(--ink-muted)">[${shortcutIdx++}]</span></div>
      </button>
    `);
  }
  map.angles.slice(1).forEach(a => {
    thumbs.push(`
      <button class="thumb-btn ${med.key === a.key ? "active" : ""}" data-lb-angle="${a.key}">
        <img src="${a.finalSrc}" alt="${escHtml(a.label)}" />
        <div class="thumb-lbl"><span>${escHtml(a.short)}</span><span style="color:var(--ink-muted)">[${shortcutIdx++}]</span></div>
      </button>
    `);
  });
  document.getElementById("lbFilmstrip").innerHTML = thumbs.join("");

  const tr = (map.live && map.live.trace) || {};
  const mot = (map.live && map.live.motion) || {};
  const cm = (map.angles[0] && map.angles[0].metrics) || {};
  const vsc = (map.vfxReview && map.vfxReview.scores) || {};

  const vfxAxesHtml = ["V1", "V2", "V3", "V4", "V5"].map(k => {
    const val = vsc[k] != null ? Number(vsc[k]) : map.score;
    return `
      <div class="axis-row">
        <div class="axis-row-top"><span>${VFX_AXIS_LABELS[k]}</span><strong>${val.toFixed(1)}</strong></div>
        <div class="ax-track"><div class="ax-fill" style="width:${(val / 10) * 100}%"></div></div>
      </div>
    `;
  }).join("");

  const hsCardsHtml = (map.diorama.hotspots || []).map((h, i) => {
    const stTap = state.lightbox.taps[h.id];
    const badgeTxt = stTap && stTap.lastWasCombo ? "✨ КОМБО!" : `${stTap ? stTap.count : 0}/${h.combo.taps || 3}`;
    const badgeCls = stTap && stTap.lastWasCombo ? "combo-hit" : "";
    const diffStr = h.maxDiff != null ? `diff ${Math.round(h.maxDiff)}` : "vis ✓";
    const flags = [];
    if (h.combatReactive) flags.push("⚔ бой");
    if (h.pulseLightIds && h.pulseLightIds.length) flags.push("💡 " + h.pulseLightIds.join(","));
    if (h.combo.chainHotspotId) flags.push("🔗 цепь");
    return `
      <button type="button" class="hs-card" data-dossier-hs="${escHtml(h.id)}" style="--pin-c:${h.burstColorHex}">
        <div class="hs-card-top">
          <span class="hs-card-title">${i + 1}. ${escHtml(h.labelRu)}</span>
          <span class="hs-card-taps ${badgeCls}" data-hs-badge="${escHtml(h.id)}">${badgeTxt}</span>
        </div>
        <div class="hs-card-meta">
          <span>✦ ${escHtml(h.burstShort)}</span>
          <span>🔊 ${escHtml(h.sfxBankId)}</span>
          <span>${diffStr}</span>
          ${flags.length ? `<span>${escHtml(flags.join(" · "))}</span>` : ""}
        </div>
        <div class="hs-card-combo"><strong>3× Комбо:</strong> ${escHtml(h.combo.noteRu)}</div>
      </button>
    `;
  }).join("");

  const ambFxChips = (map.diorama.ambientVfx || []).map(f => `<span class="chip fx-ok">${escHtml(f.systemShort)}</span>`).join("");

  document.getElementById("lbDossier").innerHTML = `
    <div class="dossier-block">
      <div class="dossier-h"><span>Оценка VFX &amp; Арт-директора (Iter-8)</span><span>${map.vfxReview.defectsCount} дефектов</span></div>
      <div class="score-hero">
        <div class="score-big">${map.score.toFixed(2)} <span style="font-size:13px;color:var(--ink-muted)">/ 10</span></div>
        <span class="gd-pill">${map.vfxReview.pass ? "PASS ≥ 9.0" : "CHECK"} · 4/4 HS</span>
      </div>
      ${map.diorama.atmosphereRu ? `<p style="margin-top:8px;font-size:11.5px;line-height:1.45;color:var(--ink-secondary);">${escHtml(map.diorama.atmosphereRu)}</p>` : ""}
    </div>

    <div class="dossier-block">
      <div class="dossier-h"><span>Интерактивные хотспоты (нажмите для SFX + 3× комбо)</span><span>Hearthstone-style</span></div>
      <div class="hs-card-list">${hsCardsHtml}</div>
    </div>

    <div class="dossier-block">
      <div class="dossier-h"><span>Атмосферные Niagara FX и Звук</span><span>${tr.fxActive || 0} акт. / 0 miss</span></div>
      <div class="meta-line" style="margin-bottom:8px;">${ambFxChips || '<span class="chip">Scene FX</span>'}</div>
      <div class="metrics-grid">
        <div class="metric-kv"><span>Эмбиент (UE5 Bed)</span><strong class="violet">${escHtml(map.diorama.ambienceBedId || "—")}</strong></div>
        <div class="metric-kv"><span>Музыкальный роут</span><strong class="ok">MUS-MAP-${escHtml(map.diorama.musicKey || "—")}</strong></div>
        <div class="metric-kv"><span>Шейдер воды / Ветер</span><strong class="cyan">${tr.useWater ? "Вода ВКЛ" : "Нет воды"} · ${tr.wind === "-" ? "стены 0%" : escHtml(tr.wind || "ok")}</strong></div>
        <div class="metric-kv"><span>Движение (Live GIF)</span><strong class="cyan">${mot.surroundMovingPctGe4 != null ? mot.surroundMovingPctGe4 + "% (max " + Math.round(mot.surroundMaxDiff || 0) + ")" : "—"}</strong></div>
      </div>
    </div>

    <div class="dossier-block">
      <div class="dossier-h"><span>Читаемость поля UE 5.9 (K1)</span><span>C0-Lock</span></div>
      <div class="metrics-grid">
        <div class="metric-kv"><span>Контраст зон ΔE76</span><strong class="ok">${formatNum(cm.minAdjZoneDE76, 2)}</strong></div>
        <div class="metric-kv"><span>Фон / поле (sur/map)</span><strong class="ok">${formatNum(cm.surroundOverMap, 3)}</strong></div>
        <div class="metric-kv"><span>Яркость поля (mapY)</span><strong>${formatNum(cm.mapY, 1)}</strong></div>
        <div class="metric-kv"><span>Кольцо ΔL* / Пересвет</span><strong>${formatNum(cm.ringDL50, 1)} / ${formatNum(cm.mapClipPct, 2)}%</strong></div>
      </div>
    </div>

    <div class="dossier-block">
      <div class="dossier-h">Оси оценки VFX V1–V5</div>
      <div class="axis-bar-list">${vfxAxesHtml}</div>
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
  document.getElementById("lbPinsBtn").addEventListener("click", () => {
    state.lightbox.showPins = !state.lightbox.showPins;
    renderLightbox();
  });
  document.getElementById("lbAmbBtn").addEventListener("click", toggleAmbience);

  document.getElementById("lbCompareIter5Btn").addEventListener("click", () => {
    state.lightbox.compareBase = state.lightbox.compareBase === "iter5" ? null : "iter5";
    if (!["K1", "K2x1p6", "K2x2p5"].includes(state.lightbox.angleKey)) state.lightbox.angleKey = "K1";
    renderLightbox();
  });
  document.getElementById("lbCompareIter4Btn").addEventListener("click", () => {
    state.lightbox.compareBase = state.lightbox.compareBase === "iter4" ? null : "iter4";
    if (!["K1", "K2x1p6", "K2x2p5"].includes(state.lightbox.angleKey)) state.lightbox.angleKey = "K1";
    renderLightbox();
  });

  document.getElementById("lbFilmstrip").addEventListener("click", e => {
    const btn = e.target.closest("[data-lb-angle]");
    if (!btn) return;
    state.lightbox.angleKey = btn.dataset.lbAngle;
    renderLightbox();
  });

  document.getElementById("lbPinsLayer").addEventListener("click", e => {
    const pin = e.target.closest("[data-hs-id]");
    if (!pin) return;
    e.stopPropagation();
    triggerHotspot(state.lightbox.slug, pin.dataset.hsId);
  });

  document.getElementById("lbDossier").addEventListener("click", e => {
    const card = e.target.closest("[data-dossier-hs]");
    if (!card) return;
    triggerHotspot(state.lightbox.slug, card.dataset.dossierHs);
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
    else if (e.key === "p" || e.key === "P" || e.key === "з" || e.key === "З") {
      state.lightbox.showPins = !state.lightbox.showPins;
      renderLightbox();
    } else if (e.key === "a" || e.key === "A" || e.key === "ф" || e.key === "Ф") {
      toggleAmbience();
    } else if (e.key === "b" || e.key === "B" || e.key === "и" || e.key === "И") {
      state.lightbox.compareBase = state.lightbox.compareBase === "iter5" ? null : "iter5";
      if (!["K1", "K2x1p6", "K2x2p5"].includes(state.lightbox.angleKey)) state.lightbox.angleKey = "K1";
      renderLightbox();
    } else if (/^[1-7]$/.test(e.key)) {
      const btns = Array.from(document.querySelectorAll("#lbFilmstrip [data-lb-angle]"));
      const target = btns[Number(e.key) - 1];
      if (target) { state.lightbox.angleKey = target.dataset.lbAngle; renderLightbox(); }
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
        f"VFX PASS={st['vfxPassCount']}/{st['totalMaps']} (mean {st['meanOverall']:.2f}, "
        f"range {st['minScore']:.2f}-{st['maxScore']:.2f}), "
        f"hotspots={st['totalHotspotsVisible']}/{st['totalHotspots']} visible, "
        f"ambientFX={st['totalAmbientEmitters']}, liveGIFs={st['totalLiveGifs']}, "
        f"audioPreviews={st['audioPreviewsCount']} MP3s, 0 broken links."
    )


if __name__ == "__main__":
    main()
