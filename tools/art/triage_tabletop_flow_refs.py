#!/usr/bin/env python3
"""Generate a non-audio motion triage & UE5 readiness index for tabletop-metal animation refs.

Separates Veo 3.1 - Lite's systemic audio-silence failure (> -60 dBFS) from genuine
motion, timing, pedestal-lock, and silhouette defects across all main-plan pairs,
side sub-queues, and S08HeroesV2 UE5 runtime assets.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sys

_COMMON_TOOLS_DIR = Path(__file__).resolve().parents[1]
if str(_COMMON_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_COMMON_TOOLS_DIR))
from _common.io import load_json as _common_load_json  # noqa: E402

SILENT_AUDIO_DBFS_THRESHOLD = -60.0
SUB_QUEUES = (
    "merlin-cast-preview-r2",
    "rosencrantz-pair-h2",
    "pilot-retakes",
    "wolf-jabberwock-h2",
    "jackalope-kakodaemon-h2",
)
USABLE_TRANSFER_STATUSES = {
    "timing_cue_only",
    "direction_cue_only",
    "onset_cue_only",
    "recovery_cue_only",
    "isolated_timing_cue_only",
    "isolated_direction_cue_only",
    "concept_direction_only",
}
SEVERE_MOTION_PATTERNS = (
    r"\bped_S\s*(?:[3-9]|\d{2,})\.",
    r"\bmaxPedestalVsStart\s*(?:[3-9]|\d{2,})\.",
    r"\btailF72_end_maxUpE\s*(?:[4-9]|\d{2,})\.",
    r"\bstartHoldF0_16_maxUpS\s*(?:[4-9]|\d{2,})\.",
    r"\b(?:turntable|yaw|orbit|spin|frozen|static statue|still image|morph|rebound|overshoot|double-beat|breaks\s+(?:start\s+hold\s+)?early|breaks\s+(?:very\s+)?early|breaks\s+immediately|never\s+(?:settles|holds|reaches)|stalls\s+halfway|lingering\s+past|lingers\s+past)\b",
)


def load_json(path: Path) -> dict:
    return _common_load_json(path)


def write_lf(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.replace("\r\n", "\n").encode("utf-8"))


def extract_variant_audio(run_path: Path) -> dict | None:
    if not run_path.exists():
        return None
    rj = load_json(run_path)
    aud = (rj.get("output") or {}).get("audioLevelsDBFS")
    if isinstance(aud, dict) and aud.get("max_volume") is not None:
        return {
            "max_volume": float(aud["max_volume"]),
            "mean_volume": float(aud["mean_volume"]) if aud.get("mean_volume") is not None else None,
        }
    return None


def parse_obs_metrics(text: str) -> dict:
    """Extract key quantitative numbers recorded in blind reviewer observations."""
    out: dict[str, float] = {}
    patterns = {
        "startHoldMaxUpS": r"startHoldF0_16_maxUpS\s+([0-9]+(?:\.[0-9]+)?)",
        "tailMaxUpE": r"tailF72_end_maxUpE\s+([0-9]+(?:\.[0-9]+)?)",
        "maxPedestalVsStart": r"maxPedestalVsStart\s+([0-9]+(?:\.[0-9]+)?)",
        "maxLowerVsStart": r"maxLowerVsStart\s+([0-9]+(?:\.[0-9]+)?)",
        "maxUpperMad": r"(?:peak\s+f\d+\s+mad|maxUpperVsStart|max\s+mad)\s+([0-9]+(?:\.[0-9]+)?)",
    }
    for key, pat in patterns.items():
        m = re.search(pat, text, flags=re.IGNORECASE)
        if m:
            out[key] = float(m.group(1))
    return out


def variant_motion_clean(obs_text: str, metrics: dict) -> bool:
    """Return True only when explicit quantitative bounds confirm clean motion/hold/pedestal lock."""
    if not obs_text or not metrics:
        return False
    # Require explicit Start-hold and Tail-hold measurements before claiming audio-only block.
    if "startHoldMaxUpS" not in metrics or "tailMaxUpE" not in metrics:
        return False
    if metrics["startHoldMaxUpS"] > 3.2:
        return False
    if metrics["tailMaxUpE"] > 3.2:
        return False
    if metrics.get("maxPedestalVsStart", 0.0) > 2.5:
        return False
    if metrics.get("maxLowerVsStart", 0.0) > 6.0:
        return False
    if metrics.get("maxUpperMad", 99.0) < 3.5:
        return False
    for pat in SEVERE_MOTION_PATTERNS:
        if re.search(pat, obs_text, flags=re.IGNORECASE):
            return False
    return True


def classify_pair(
    clip_id: str,
    vp_status: str,
    review: dict | None,
    audio_a: dict | None,
    audio_b: dict | None,
    hold_reason: str | None,
) -> dict:
    audio_a_max = audio_a["max_volume"] if audio_a else None
    audio_b_max = audio_b["max_volume"] if audio_b else None
    audio_failed_a = audio_a_max is not None and audio_a_max > SILENT_AUDIO_DBFS_THRESHOLD
    audio_failed_b = audio_b_max is not None and audio_b_max > SILENT_AUDIO_DBFS_THRESHOLD

    if vp_status not in ("reviewed", "retake") or review is None:
        return {
            "tier": "hold_provider_blocked",
            "decision": vp_status,
            "preferredConcept": None,
            "transferStatus": None,
            "primaryProposedCue": False,
            "audioBlockedOnly": False,
            "audioMaxDBFS": {"A": audio_a_max, "B": audio_b_max},
            "recommendedAction": hold_reason or "provider_or_source_hold",
            "candidateCues": [],
            "metricsByVariant": {},
            "rigNotes": hold_reason or "",
        }

    decision = review.get("decision")
    winner = review.get("winner")
    preferred = review.get("preferredConcept") or review.get("preferredVariant")
    if preferred == "none":
        preferred = None
    transfer = review.get("transfer") or {}
    transfer_status = transfer.get("status")
    candidate_cues = transfer.get("candidateCues") or []
    rig_notes = transfer.get("rigNotes") or review.get("rigNotes") or ""
    aliases = review.get("aliases") or {}
    shared_obs = review.get("sharedObservation") or {}

    obs_by_var: dict[str, str] = {}
    metrics_by_var: dict[str, dict] = {}
    if isinstance(shared_obs, dict):
        for k, txt in shared_obs.items():
            if not isinstance(txt, str):
                continue
            real_v = aliases.get(k, k)
            if real_v in ("A", "B"):
                obs_by_var[real_v] = txt
                metrics_by_var[real_v] = parse_obs_metrics(txt)

    reviewers = review.get("reviewers") or []
    reviewer_blob = " ".join(str(r.get("evidence") or "") for r in reviewers)
    primary_proposed_cue = bool(re.search(r"timing_cue_only|direction_cue_only|onset_cue_only", reviewer_blob, re.IGNORECASE))

    if vp_status == "reviewed" or decision in ("A", "B", "accept_A", "accept_B", "accept_both"):
        return {
            "tier": "tier0_accepted",
            "decision": decision,
            "preferredConcept": winner if winner in ("A", "B") else preferred,
            "transferStatus": transfer_status,
            "primaryProposedCue": primary_proposed_cue,
            "audioBlockedOnly": False,
            "audioMaxDBFS": {"A": audio_a_max, "B": audio_b_max},
            "recommendedAction": f"accepted_reference:{winner or preferred or decision}",
            "candidateCues": candidate_cues,
            "metricsByVariant": metrics_by_var,
            "rigNotes": rig_notes,
        }

    clean_vars = [v for v in ("A", "B") if variant_motion_clean(obs_by_var.get(v, ""), metrics_by_var.get(v, {}))]
    audio_blocked_only = bool(clean_vars) and (audio_failed_a or audio_failed_b)

    if audio_blocked_only:
        pick = preferred if preferred in clean_vars else clean_vars[0]
        tier = "tier1_usable_if_muted"
        action = f"mute_and_use_variant:{pick}"
    elif (
        transfer_status in USABLE_TRANSFER_STATUSES
        or bool(candidate_cues)
        or preferred in ("A", "B")
        or primary_proposed_cue
    ):
        tier = "tier2_cue_or_preferred_concept"
        label = preferred or transfer_status or "timing_cue"
        action = f"use_as_timing_or_direction_cue:{label}"
    else:
        tier = "tier3_native_rig_authority"
        action = "keep_native_ue5_clip_as_authority"

    return {
        "tier": tier,
        "decision": decision,
        "preferredConcept": preferred,
        "transferStatus": transfer_status,
        "primaryProposedCue": primary_proposed_cue,
        "audioBlockedOnly": audio_blocked_only,
        "audioMaxDBFS": {"A": audio_a_max, "B": audio_b_max},
        "recommendedAction": action,
        "candidateCues": candidate_cues,
        "metricsByVariant": metrics_by_var,
        "rigNotes": rig_notes,
    }


def scan_ue5_roster(repo: Path) -> list[dict]:
    heroes = load_json(repo / "unreal/Unmatched/Config/Heroes/S08HeroesV2.json")["fighters"]
    pc = repo / "unreal/Unmatched/Content/PipelineCandidates"
    rows = []
    for f in heroes:
        key = f["key"]
        d = pc / key
        uassets = sorted(p.name for p in d.rglob("*.uasset")) if d.exists() else []
        am_clips = sorted(u[:-7] for u in uassets if u.startswith("AM_"))
        has_metal_sk = any(u.startswith("SK_") and "TabletopMetal.uasset" in u for u in uassets)
        has_any_sk = any(u.startswith("SK_") and not u.endswith("_Skeleton.uasset") for u in uassets)
        rows.append(
            {
                "key": key,
                "fighterName": f.get("fighterName"),
                "assetId": f.get("artHubAssetId"),
                "stage": f.get("stage"),
                "animationSourceStage": f.get("animationSourceStage"),
                "hasTabletopMetalSK": has_metal_sk,
                "hasAnySK": has_any_sk,
                "amCount": len(am_clips),
                "amClips": am_clips,
                "idleOnlyExpected": key in ("Alice", "Bigfoot"),
            }
        )
    return rows


def scan_sub_queues(repo: Path) -> list[dict]:
    tm = repo / "docs/art-pipeline/animation-refs/tabletop-metal"
    out = []
    for sub in SUB_QUEUES:
        vp_p = tm / sub / "video-plan.json"
        gp_p = tm / sub / "gemini-progress.json"
        if not vp_p.exists():
            continue
        vp = load_json(vp_p)
        gp = load_json(gp_p) if gp_p.exists() else {}
        clip_statuses = Counter()
        clips = []
        for fig in vp.get("figures", []):
            fk = fig.get("key") or fig.get("fighterKey")
            aid = fig.get("assetId")
            for cl in fig.get("clips", []):
                st = cl.get("status")
                clip_statuses[st] += 1
                clips.append({"id": cl.get("id"), "fighterKey": fk, "assetId": aid, "type": cl.get("type"), "status": st})
        att_statuses = Counter(a.get("status") for a in gp.get("attempts", []))
        out.append(
            {
                "subQueue": sub,
                "totalClips": len(clips),
                "clipStatuses": dict(clip_statuses),
                "verifiedPairs": gp.get("verifiedPairs", 0),
                "verifiedVariants": gp.get("verifiedVariants", 0),
                "attemptStatuses": dict(att_statuses),
                "clips": clips,
            }
        )
    return out


def build_report(repo: Path) -> dict:
    tm = repo / "docs/art-pipeline/animation-refs/tabletop-metal"
    fc = tm / "flow-continuation"
    vp = load_json(tm / "video-plan.json")
    q = load_json(fc / "queue.json")
    gp = load_json(tm / "gemini-progress.json")

    q_pairs = {p["clip"]: p for p in q.get("pairs", [])}
    q_incomp = q.get("incompletePairs", {})
    source_holds = {}
    if isinstance(q.get("sourceHold"), dict) and q["sourceHold"].get("figure"):
        source_holds[q["sourceHold"]["figure"]] = q["sourceHold"].get("reason")
    for fk, hd in (q.get("additionalSourceHolds") or {}).items():
        source_holds[fk] = hd.get("reason")

    ue_rows = scan_ue5_roster(repo)
    ue_by_key = {r["key"]: r for r in ue_rows}

    entries = []
    tier_counts = Counter()
    audio_all_max: list[float] = []
    audio_pass_count = 0

    for fig in vp["figures"]:
        fk = fig.get("key") or fig.get("fighterKey")
        aid = fig["assetId"]
        for cl in fig["clips"]:
            cid = cl["id"]
            act = cid.split("-", 1)[1]
            clip_dir = repo / "art/animation-refs" / aid / "tabletop-metal" / fk / act
            rev_p = clip_dir / "review.json"
            rev = load_json(rev_p) if rev_p.exists() else None
            audio_a = extract_variant_audio(clip_dir / "A/run.json")
            audio_b = extract_variant_audio(clip_dir / "B/run.json")
            for a in (audio_a, audio_b):
                if a is not None:
                    audio_all_max.append(a["max_volume"])
                    if a["max_volume"] <= SILENT_AUDIO_DBFS_THRESHOLD:
                        audio_pass_count += 1

            hold_reason = None
            if cid in q_incomp:
                hold_reason = f"incomplete_pair:{q_incomp[cid].get('status')}"
            elif fk in source_holds and cl["status"] not in ("reviewed", "retake"):
                hold_reason = f"source_hold:{source_holds[fk]}"

            triage = classify_pair(cid, cl["status"], rev, audio_a, audio_b, hold_reason)
            tier_counts[triage["tier"]] += 1

            qp = q_pairs.get(cid)
            ue_info = ue_by_key.get(fk, {})
            entries.append(
                {
                    "clip": cid,
                    "fighterKey": fk,
                    "assetId": aid,
                    "action": act,
                    "videoPlanStatus": cl["status"],
                    "provider": "Google Flow" if qp and qp.get("status") == "verified" else ("Google Gemini" if cl["status"] in ("reviewed", "retake") else None),
                    "hasUe5Clip": f"AM_{fk}_{act}" in ue_info.get("amClips", []),
                    "ue5AmCount": ue_info.get("amCount", 0),
                    **triage,
                }
            )

    audio_sorted = sorted(audio_all_max)
    sub_queues = scan_sub_queues(repo)
    return {
        "schema": "unmatched.tabletop.non-audio-triage/1",
        "generatedAt": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "audioGateThresholdDBFS": SILENT_AUDIO_DBFS_THRESHOLD,
        "summary": {
            "mainPlanClips": len(entries),
            "verifiedPairs": gp.get("verifiedPairs"),
            "verifiedVariants": gp.get("verifiedVariants"),
            "tierCounts": dict(tier_counts),
            "audioAudit": {
                "videosMeasured": len(audio_sorted),
                "passedSilentGate": audio_pass_count,
                "passRatePercent": round(100.0 * audio_pass_count / len(audio_sorted), 2) if audio_sorted else 0.0,
                "minMaxVolumeDBFS": audio_sorted[0] if audio_sorted else None,
                "medianMaxVolumeDBFS": audio_sorted[len(audio_sorted) // 2] if audio_sorted else None,
                "maxMaxVolumeDBFS": audio_sorted[-1] if audio_sorted else None,
            },
            "ue5Roster": {
                "totalFighters": len(ue_rows),
                "withFourPlusAnims": sum(1 for r in ue_rows if r["amCount"] >= 4),
                "idleOnlyFighters": [r["key"] for r in ue_rows if r["amCount"] < 4],
                "nonTabletopMetalSK": [r["key"] for r in ue_rows if not r["hasTabletopMetalSK"]],
            },
            "subQueues": [
                {
                    "subQueue": sq["subQueue"],
                    "totalClips": sq["totalClips"],
                    "verifiedPairs": sq["verifiedPairs"],
                    "clipStatuses": sq["clipStatuses"],
                }
                for sq in sub_queues
            ],
        },
        "subQueues": sub_queues,
        "ue5Roster": ue_rows,
        "clips": entries,
    }


def render_markdown(report: dict) -> str:
    s = report["summary"]
    tc = s["tierCounts"]
    aa = s["audioAudit"]
    ue = s["ue5Roster"]
    lines = [
        "# Tabletop-Metal Non-Audio Motion Triage & UE5 Readiness Index",
        "",
        f"- **Main plan clips:** {s['mainPlanClips']} (`verifiedPairs={s['verifiedPairs']}`, `verifiedVariants={s['verifiedVariants']}`)",
        f"- **Audio gate (`<= {report['audioGateThresholdDBFS']} dBFS`) audit:** **{aa['passedSilentGate']}/{aa['videosMeasured']} ({aa['passRatePercent']}%)** passed (`min={aa['minMaxVolumeDBFS']} dBFS`, `median={aa['medianMaxVolumeDBFS']} dBFS`, `max={aa['maxMaxVolumeDBFS']} dBFS`). Veo 3.1 - Lite cannot satisfy silent-audio checks without post-mute (`ffmpeg -an`).",
        f"- **UE5 roster (`S08HeroesV2.json`):** **{ue['withFourPlusAnims']}/{ue['totalFighters']}** fighters have `>= 4` `AM_*.uasset` clips (`idleOnly`: {', '.join(ue['idleOnlyFighters']) or 'none'}; legacy H2LD/Rig non-TabletopMetal SK: {', '.join(ue['nonTabletopMetalSK']) or 'none'}).",
        "",
        "## Triage Tier Breakdown (Main 53-Figure Plan)",
        "",
        "| Tier | Count | Meaning |",
        "| --- | ---: | --- |",
        f"| `tier0_accepted` | {tc.get('tier0_accepted', 0)} | Accepted as production reference in blind review |",
        f"| `tier1_usable_if_muted` | {tc.get('tier1_usable_if_muted', 0)} | Motion/hold/pedestal clean in observations; blocked primarily by audio |",
        f"| `tier2_cue_or_preferred_concept` | {tc.get('tier2_cue_or_preferred_concept', 0)} | Has dual-reviewer `preferredConcept`, `transfer.status` cue, or primary timing/direction cue usable once muted |",
        f"| `tier3_native_rig_authority` | {tc.get('tier3_native_rig_authority', 0)} | Genuine motion/pedestal/timing defects — keep native installed UE5 `AM_*.uasset` as authority |",
        f"| `hold_provider_blocked` | {tc.get('hold_provider_blocked', 0)} | Provider/third-party/policy holds (`TheGenie` 3, `RobinHood` 3, `LittleRed` 2, `MuhammadAli` 4) |",
        "",
        "## Side Sub-Queues Status",
        "",
        "| Sub-Queue | Total Clips | Verified Pairs | Status Breakdown |",
        "| --- | ---: | ---: | --- |",
    ]
    for sq in s["subQueues"]:
        st_str = ", ".join(f"{k}: {v}" for k, v in sorted(sq["clipStatuses"].items()))
        lines.append(f"| `{sq['subQueue']}` | {sq['totalClips']} | {sq['verifiedPairs']} | {st_str} |")

    lines.extend(["", "## Actionable Non-Audio Candidates (`tier0`, `tier1`, `tier2`)", ""])
    lines.append("| Clip | Tier | Preferred | Transfer | Audio Max (A / B dBFS) | UE5 Clip | Action |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- |")
    for row in report["clips"]:
        if row["tier"] in ("tier0_accepted", "tier1_usable_if_muted", "tier2_cue_or_preferred_concept"):
            aa_s = row["audioMaxDBFS"]["A"]
            ab_s = row["audioMaxDBFS"]["B"]
            aud_txt = f"{aa_s if aa_s is not None else '-'} / {ab_s if ab_s is not None else '-'}"
            lines.append(
                f"| `{row['clip']}` | `{row['tier']}` | `{row['preferredConcept'] or '-'}` | `{row['transferStatus'] or '-'}` | {aud_txt} | {'yes' if row['hasUe5Clip'] else 'no'} | `{row['recommendedAction']}` |"
            )

    lines.extend(["", "## Provider Holds (`hold_provider_blocked`)", ""])
    lines.append("| Clip | Video Plan Status | Audio A dBFS | UE5 Clip | Reason |")
    lines.append("| --- | --- | --- | --- | --- |")
    for row in report["clips"]:
        if row["tier"] == "hold_provider_blocked":
            aa_s = row["audioMaxDBFS"]["A"]
            lines.append(
                f"| `{row['clip']}` | `{row['videoPlanStatus']}` | {aa_s if aa_s is not None else '-'} | {'yes' if row['hasUe5Clip'] else 'no'} | {row['recommendedAction']} |"
            )
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--out-json", type=Path, default=None)
    parser.add_argument("--out-md", type=Path, default=None)
    parser.add_argument("--check", action="store_true", help="Exit non-zero if committed triage files differ (ignoring generatedAt).")
    args = parser.parse_args()

    repo = args.repo.resolve()
    fc = repo / "docs/art-pipeline/animation-refs/tabletop-metal/flow-continuation"
    out_json = args.out_json or (fc / "non-audio-triage.json")
    out_md = args.out_md or (fc / "non-audio-triage.md")

    report = build_report(repo)
    md = render_markdown(report)

    if args.check:
        if not out_json.exists() or not out_md.exists():
            print("FAIL: triage output files missing", file=sys.stderr)
            return 1
        existing = load_json(out_json)
        existing_cmp = {k: v for k, v in existing.items() if k != "generatedAt"}
        new_cmp = {k: v for k, v in report.items() if k != "generatedAt"}
        if existing_cmp != new_cmp or out_md.read_text(encoding="utf-8") != md:
            print("FAIL: non-audio-triage outputs are stale; re-run tools/art/triage_tabletop_flow_refs.py", file=sys.stderr)
            return 1
        print("OK: non-audio-triage outputs are up to date")
        return 0

    write_lf(out_json, json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    write_lf(out_md, md)
    print(json.dumps(report["summary"], indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
