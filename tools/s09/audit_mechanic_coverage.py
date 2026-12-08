#!/usr/bin/env python3
"""
Cross-references live runtime-resolved card catalog (453 unique cards, 62 EffectTypes, 36 WhenKinds)
against one or more real-UI tournament / scripted-mechanics run directories (checkpoint.json / mechanic-audit.json)
and outputs exact coverage & gap diagnostics.
"""
from __future__ import annotations

import argparse
import collections
import json
import sys
from pathlib import Path
from typing import Any

# Reuse live Prisma + runtime effect resolver from build_qa_hand_matrix.py
sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_qa_hand_matrix import load_resolved_cards


def main() -> int:
    ap = argparse.ArgumentParser(description="Audit 453-card / 62-EffectType / 36-WhenKind coverage across runs")
    ap.add_argument("run_dirs", nargs="+", type=Path)
    ap.add_argument("--out-md", type=Path, default=None)
    args = ap.parse_args()

    cards = load_resolved_cards()
    all_card_ids = {c["cardId"]: c for c in cards}
    all_effect_types: dict[str, list[str]] = collections.defaultdict(list)
    all_when_kinds: dict[str, list[str]] = collections.defaultdict(list)
    vanilla_ids: set[str] = set()
    for c in cards:
        effs = c.get("resolvedEffects") or []
        if not effs:
            vanilla_ids.add(c["cardId"])
        for e in effs:
            all_effect_types[e["type"]].append(f"{c['heroSlug']}:{c['name']}")
            wk = (e.get("when") or {}).get("kind")
            if wk:
                all_when_kinds[wk].append(f"{c['heroSlug']}:{c['name']}")

    cards_played_ui: set[str] = set()
    cards_played_srv: set[str] = set()
    cards_eff_verified: set[str] = set()
    eff_verified: dict[str, int] = collections.defaultdict(int)
    when_verified: dict[str, int] = collections.defaultdict(int)
    special_totals: dict[str, int] = collections.defaultdict(int)
    bugs_total: dict[str, int] = collections.defaultdict(int)
    rej_total: dict[str, int] = collections.defaultdict(int)
    failed_events: list[dict[str, Any]] = []
    run_summaries: list[dict[str, Any]] = []

    for rd in args.run_dirs:
        sp = rd / "summary.json"
        if not sp.exists():
            sp = rd / "checkpoint.json"
        if not sp.exists():
            print(f"[WARN] Missing summary.json in {rd}", file=sys.stderr)
            continue
        data = json.loads(sp.read_text(encoding="utf-8"))
        for _slug, cids in (data.get("cardsCoveredBySlug") or {}).items():
            cards_played_ui.update(cids)
        for k, v in (data.get("bugTally") or {}).items():
            bugs_total[k] += v
        for k, v in (data.get("rejectionTally") or {}).items():
            rej_total[k] += v
        ma = data.get("mechanicAudit") or {}
        cards_played_srv.update(ma.get("cardsPlayedServer") or [])
        cards_eff_verified.update(ma.get("cardsEffectVerified") or [])
        for k, v in (ma.get("effectTypesVerified") or {}).items():
            eff_verified[k] += v
        for k, v in (ma.get("whenKindsVerified") or {}).items():
            when_verified[k] += v
        for k, v in (ma.get("specialMechanics") or {}).items():
            special_totals[k] += v
        failed_events.extend(ma.get("failedMechanicEvents") or [])
        run_summaries.append({
            "dir": rd.name,
            "mode": ma.get("mode", "?"),
            "completed": data.get("completedMatches", 0),
            "finished": data.get("finishedMatches", 0),
            "stalled": data.get("stalledMatches", 0),
            "timeout": data.get("timeoutMatches", 0),
            "crashed": data.get("crashedMatches", 0),
            "bugs": sum((data.get("bugTally") or {}).values()),
            "rej": sum((data.get("rejectionTally") or {}).values()),
        })

    # Vanilla cards count as effect-verified as soon as played in UI/server
    combined_played = cards_played_ui | cards_played_srv
    effective_verified_cards = cards_eff_verified | (vanilla_ids & combined_played)

    missing_cards = [all_card_ids[cid] for cid in sorted(set(all_card_ids) - combined_played)]
    missing_eff_types = sorted(set(all_effect_types) - set(eff_verified))
    missing_when_kinds = sorted(set(all_when_kinds) - set(when_verified))

    lines = [
        "# Сводный аудит покрытия карт и механик (Real-UI UE5)",
        "",
        "## Сводка по прогонам",
        "",
        "| Прогон | Режим | Завершено | FINISHED | STALLED | TIMEOUT | CRASH | Баги | Отказы |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for r in run_summaries:
        lines.append(
            f"| `{r['dir']}` | `{r['mode']}` | {r['completed']} | {r['finished']} | {r['stalled']} | {r['timeout']} | {r['crashed']} | {r['bugs']} | {r['rej']} |"
        )
    lines += [
        "",
        "## Итоги покрытия",
        "",
        f"- **Уникальные карты сыграны в реальном UI:** `{len(combined_played)} / {len(all_card_ids)}` (`{100.0*len(combined_played)/len(all_card_ids):.1f}%`)",
        f"- **Карты с подтверждённым срабатыванием эффекта (или vanilla):** `{len(effective_verified_cards)} / {len(all_card_ids)}` (`{100.0*len(effective_verified_cards)/len(all_card_ids):.1f}%`)",
        f"- **EffectTypes подтверждены (`APPLIED`/`CHOICE`):** `{len(set(all_effect_types) & set(eff_verified))} / {len(all_effect_types)}`",
        f"- **WhenKinds подтверждены (`whenPassed=true`):** `{len(set(all_when_kinds) & set(when_verified))} / {len(all_when_kinds)}`",
        f"- **Сбои эффектов (`FAILED`/`MANUAL`):** `{len(failed_events)}`",
        f"- **Всего UI/HUD багов:** `{sum(bugs_total.values())}` (`{dict(bugs_total)}`)",
        f"- **Всего клиентских отказов (`rej`):** `{sum(rej_total.values())}`",
        "",
        "### Спецмеханики (подтверждённые события)",
        "",
    ]
    for k, v in sorted(special_totals.items()):
        lines.append(f"- `{k}`: **{v}**")

    if missing_cards:
        lines += ["", f"### Непокрытые карты ({len(missing_cards)})", ""]
        for c in missing_cards[:40]:
            lines.append(f"- `{c['heroSlug']}` — **{c['name']}** (`{c['cardType']}`, `{c['cardId']}`)")
    if missing_eff_types:
        lines += ["", f"### Неподтверждённые EffectTypes ({len(missing_eff_types)})", ""]
        for et in missing_eff_types:
            lines.append(f"- `{et}` (примеры: {', '.join(all_effect_types[et][:3])})")
    if missing_when_kinds:
        lines += ["", f"### Неподтверждённые WhenKinds ({len(missing_when_kinds)})", ""]
        for wk in missing_when_kinds:
            lines.append(f"- `{wk}` (примеры: {', '.join(all_when_kinds[wk][:3])})")
    if failed_events:
        lines += ["", f"### Сбои эффектов ({len(failed_events)})", ""]
        for fe in failed_events[:25]:
            lines.append(f"- match `{fe.get('match')}` `{fe.get('host')} vs {fe.get('joiner')}`: `{fe.get('card')}` `{fe.get('type')}` -> `{fe.get('outcome')}` ({fe.get('note')})")

    report = "\n".join(lines) + "\n"
    if args.out_md:
        args.out_md.write_text(report, encoding="utf-8")
    print(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
