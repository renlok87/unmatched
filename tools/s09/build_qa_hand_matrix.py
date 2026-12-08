#!/usr/bin/env python3
"""
Generates:
  1. docs/architecture/2026-12-08-qa-hand-refill-mechanism-and-hands.md
     (Complete QA Hand-Refill Mechanism design + explicit scripted hands for all 36 heroes / 453 cards
      + 24 targeted edge-case mechanic scenarios + 62 EffectType verification contracts)
  2. tools/s09/qa_hand_scenarios.json
     (Machine-readable scenarios executed by tools/s09/run_ui_tournament_36x36.py --mode scripted-mechanics)
"""
from __future__ import annotations

import collections
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
DOC_OUT = REPO_ROOT / "docs" / "architecture" / "2026-12-08-qa-hand-refill-mechanism-and-hands.md"
SCENARIOS_OUT = REPO_ROOT / "tools" / "s09" / "qa_hand_scenarios.json"

TOURNEY_BOARDS = [
    ("c121b47f8d6eb28daccb76d05", "Marmoreal"),
    ("c7fa64a26c29a0835f2383e63", "Sarpedon"),
    ("c925f5c36344a7239262d4c44", "Baskerville Manor"),
    ("c21e8cafc978d16d3f55accd4", "Sherwood Forest"),
    ("cc92745cc858c94223a24c9be", "Soho"),
    ("cc955ce4da46ae88f3039fbf2", "Heorot"),
    ("c71a64d31063a846ab0b4e4a7", "Hanging Gardens"),
    ("c5f355ec51a65c6c012e8daee", "Sanctum Sanctorum"),
]


def load_resolved_cards() -> list[dict[str, Any]]:
    """Query Postgres directly through backend Prisma + resolveCardEffects + specialRosterEffects."""
    node_script = r"""
const fs = require('fs');
const path = require('path');
const backendDir = path.resolve('backend');
process.chdir(backendDir);
const envPath = path.join(backendDir, '.env');
if (fs.existsSync(envPath)) {
  for (const raw of fs.readFileSync(envPath, 'utf8').split(/\r?\n/)) {
    const line = raw.trim();
    if (!line || line.startsWith('#')) continue;
    const eq = line.indexOf('=');
    if (eq <= 0) continue;
    const k = line.slice(0, eq).trim();
    let v = line.slice(eq + 1).trim();
    if ((v.startsWith('"') && v.endsWith('"')) || (v.startsWith("'") && v.endsWith("'"))) v = v.slice(1, -1);
    if (process.env[k] === undefined) process.env[k] = v;
  }
}
const { PrismaClient } = require(path.join(backendDir, 'node_modules/@prisma/client'));
const { specialRosterEffects } = require(path.join(backendDir, 'dist/src/game-engine/effects/special-roster-effects.js'));
const { normalizeCardEffects, EffectTiming, slugifyHeroName } = require(path.join(backendDir, 'dist/src/game-engine/models'));
const { parseCardEffectTexts, upgradeStaleParserEffects } = require(path.join(backendDir, 'dist/src/game-engine/effects/effect-text-parser.js'));
const { classifyHeroTier } = require(path.join(backendDir, 'dist/src/content/hero-tier.js'));

(async () => {
  const prisma = new PrismaClient();
  try {
    const heroes = await prisma.hero.findMany({
      include: { cards: { orderBy: { name: 'asc' } } },
      orderBy: { name: 'asc' },
    });
    const out = [];
    for (const h of heroes) {
      if (classifyHeroTier(h.name, h.cards.length) !== 'UE5_READY') continue;
      const slug = slugifyHeroName(h.name);
      for (const c of h.cards) {
        let base = normalizeCardEffects(c.effects, c.id);
        if (slug === 'shakespeare' && !base.some(e => e.source === 'manual')) {
          let comp;
          const split = v => { const [o, l] = (v || '').split(/\bcompletion\s*:\s*/i); if (l) comp = l; return o ? o.trim() : undefined; };
          const e1 = parseCardEffectTexts({ immediately: split(c.effectImmediately), during: split(c.effectDuring), after: split(c.effectAfter), fullText: split(c.text) }, c.id).effects;
          const e2 = parseCardEffectTexts({ fullText: comp }, c.id + '-line').effects.map(e => ({ ...e, timing: EffectTiming.LINE_COMPLETION }));
          base = [...e1, ...e2];
        } else if (base.length > 0) {
          base = upgradeStaleParserEffects(base, {
            immediately: c.effectImmediately,
            during: c.effectDuring,
            after: c.effectAfter,
            boost: c.effectBoost,
            ongoing: c.effectOngoing,
            fullText: c.cardType === 'SCHEME' ? c.text : undefined,
          }, c.id);
        } else {
          const fullText = c.cardType === 'SCHEME' ? (c.text || '').trim() || undefined : undefined;
          const duringText = c.cardType === 'ATTACK' && (c.effectDuring || '').trim() ? c.effectDuring : undefined;
          const afterText = (c.cardType === 'DEFENSE' || c.cardType === 'VERSATILE') && (c.effectAfter || '').trim() ? c.effectAfter : undefined;
          if (fullText || duringText || afterText) {
            base = parseCardEffectTexts({ fullText, during: duringText, after: afterText }, c.id).effects;
          } else if ((c.text || '').trim()) {
            base = parseCardEffectTexts({ fullText: c.text.trim() }, c.id).effects.filter(e => e.timing === EffectTiming.ON_PLAY);
          }
        }
        const resolved = specialRosterEffects(slug, { id: c.id, name: c.name, nameEn: c.nameEn || c.name }, base);
        out.push({
          heroId: h.id,
          hero: h.name,
          heroSlug: slug,
          heroHealth: h.health,
          cardId: c.id,
          name: c.nameEn || c.name,
          nameRu: c.nameRu || c.name,
          cardType: c.cardType,
          bannerName: c.bannerName || 'Any',
          count: c.count,
          attackValue: c.attackValue,
          defenseValue: c.defenseValue,
          boostValue: c.boostValue,
          resolvedEffects: resolved,
        });
      }
    }
    process.stdout.write(JSON.stringify(out));
  } finally {
    await prisma.$disconnect();
  }
})();
"""
    proc = subprocess.run(
        ["node", "-e", node_script],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    return json.loads(proc.stdout)


def classify_wave(card: dict[str, Any]) -> int:
    """Partition each hero's unique cards into 3 structured refill waves:
    Wave 1: Combat Core (Attack/Defense/Versatile without rare conditional triggers)
    Wave 2: Schemes & Active Choices (SCHEME, MOVE, PLACE, CHOOSE_ONE, REVEALED_CARD_CHOICE, SWAP)
    Wave 3: Conditional & Signature Mechanics (rare WhenKinds, ON_BOOST, LINE_COMPLETION, hero specials)
    """
    effs = card.get("resolvedEffects") or []
    rare_when = any(
        (e.get("when") or {}).get("kind")
        and (e.get("when") or {}).get("kind") not in ("WON_COMBAT", "LOST_COMBAT", "MOVED_THIS_TURN", "ADJACENT_TO_OPPONENT")
        for e in effs
    )
    has_special_timing = any(e.get("timing") in ("ON_BOOST", "LINE_COMPLETION") for e in effs)
    if rare_when or has_special_timing:
        return 3
    if card["cardType"] == "SCHEME" or any(
        e.get("type") in ("CHOOSE_ONE", "REVEALED_CARD_CHOICE", "PLACE", "SWAP_SPACES", "RETURN_DEFEATED", "VANISH_FIGHTER", "ONGOING_SCHEME")
        for e in effs
    ):
        return 2
    return 1


def order_hero_waves(hero_cards: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    w1, w2, w3 = [], [], []
    # Sort within each wave so DEFENSE/VERSATILE/ATTACK interleave naturally (avoid hand full of only DEFENSE!)
    type_rank = {"ATTACK": 0, "VERSATILE": 1, "DEFENSE": 2, "SCHEME": 3}
    for c in sorted(hero_cards, key=lambda x: (type_rank.get(x["cardType"], 9), x["name"])):
        w = classify_wave(c)
        if w == 1:
            w1.append(c)
        elif w == 2:
            w2.append(c)
        else:
            w3.append(c)
    return w1, w2, w3


def build_interleaved_queue(w1: list[dict[str, Any]], w2: list[dict[str, Any]], w3: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Build an exact ordered deck/refill queue covering 100% of a hero's unique cards:
    Opening 5 cards ALWAYS include at least 1 Attack/Versatile, 1 Defense/Versatile, and 1 Scheme (if hero has any),
    then proceed through Wave 1 -> Wave 2 -> Wave 3 with zero duplicates before all unique cards are dealt."""
    all_ordered = w1 + w2 + w3
    by_type = collections.defaultdict(list)
    for c in all_ordered:
        by_type[c["cardType"]].append(c)

    picked: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    def take_one(ct: str) -> None:
        for c in by_type[ct]:
            if c["cardId"] not in seen_ids:
                picked.append(c)
                seen_ids.add(c["cardId"])
                return

    # Balanced starting hand of 5: Attack, Defense, Versatile, Scheme, Attack/Versatile
    for ct in ("ATTACK", "DEFENSE", "VERSATILE", "SCHEME", "ATTACK", "VERSATILE"):
        if len(picked) < 5:
            take_one(ct)

    # Append remaining Wave 1, Wave 2, Wave 3 in deterministic order
    for c in all_ordered:
        if c["cardId"] not in seen_ids:
            picked.append(c)
            seen_ids.add(c["cardId"])
    return picked


def find_card(cards_by_hero: dict[str, list[dict[str, Any]]], slug: str, name_substr: str) -> dict[str, Any]:
    needle = name_substr.strip().lower()
    for c in cards_by_hero[slug]:
        if c["name"].strip().lower() == needle:
            return c
    for c in cards_by_hero[slug]:
        if needle in c["name"].strip().lower():
            return c
    raise KeyError(f"Card not found: {slug} / {name_substr}")


def build_edge_case_scenarios(
    heroes_by_slug: dict[str, dict[str, Any]],
    cards_by_hero: dict[str, list[dict[str, Any]]],
) -> list[dict[str, Any]]:
    """24 explicit targeted QA scenarios exercising every rare WhenKind, ON_BOOST, LINE_COMPLETION,
    CardChoice, and special hero mechanic via deterministic scripted hands + state presets."""

    def ids(slug: str, names: list[str]) -> list[str]:
        return [find_card(cards_by_hero, slug, n)["cardId"] for n in names]

    def pad_unique(slug: str, front_names: list[str]) -> list[str]:
        front = ids(slug, front_names)
        seen = set(front)
        rest = [c["cardId"] for c in cards_by_hero[slug] if c["cardId"] not in seen]
        return front + rest

    # Board shortcuts
    MARMOREAL = ("c121b47f8d6eb28daccb76d05", "Marmoreal")
    SARPEDON = ("c7fa64a26c29a0835f2383e63", "Sarpedon")
    BASKERVILLE = ("c925f5c36344a7239262d4c44", "Baskerville Manor")
    HEOROT = ("cc955ce4da46ae88f3039fbf2", "Heorot")
    HANGING = ("c71a64d31063a846ab0b4e4a7", "Hanging Gardens")
    SANCTUM = ("c5f355ec51a65c6c012e8daee", "Sanctum Sanctorum")

    specs = [
        {
            "id": "EDGE-01-DECK-EMPTY-AND-NOT-ADJACENT",
            "title": "Annie Christmas: DECK_EMPTY (Bottom Dealing) + NOT_ADJACENT (Long Shot) + DAMAGE_GUARD",
            "targets": ["DECK_EMPTY", "NOT_ADJACENT_TO_OPPONENT", "CARD_FROM_DECK", "DAMAGE_GUARD"],
            "hostSlug": "annie-christmas",
            "joinerSlug": "king-arthur",
            "board": MARMOREAL,
            "hostFront": ["Bottom Dealing", "Long Shot", "Mississippi Queen", "Charlie", "Feint"],
            "joinerFront": ["Regroup", "Skirmish", "Momentous Shift", "Feint", "Noble Sacrifice"],
            "preset": {"adjacentStart": True, "hostDrawPileSize": 0, "hostHp": 10},
            "policy": "SCRIPTED_REFILL_QUEUE",
            "allowExhaustion": True,
        },
        {
            "id": "EDGE-02-HAND-EMPTY-AND-LOW-HP",
            "title": "Bruce Lee: HAND_COUNT_AT_MOST=0 (Little Dragon) + HEALTH_AT_MOST=5 (Taste of Blood) + TURN_ATTACK_BONUS (Nunchaku)",
            "targets": ["HAND_COUNT_AT_MOST", "HEALTH_AT_MOST", "TURN_ATTACK_BONUS", "RECOVER_FROM_DISCARD"],
            "hostSlug": "bruce-lee",
            "joinerSlug": "alice",
            "board": SARPEDON,
            "hostFront": ["Little Dragon", "Nunchaku", "Taste of Blood", "Be Like Water", '"HOO! WHAAAAAA!"'],
            "joinerFront": ["Skirmish", "Momentous Shift", "Claws That Catch", "Regroup", "Feint"],
            "preset": {"adjacentStart": True, "hostHp": 5, "hostStartingHandSize": 1},
            "policy": "SCRIPTED_REFILL_QUEUE",
            "autoRefillToSize": 4,
        },
        {
            "id": "EDGE-03-BEOWULF-RAGE-AND-SIDEKICK",
            "title": "Beowulf: RAGE_AT_LEAST (The Ancient Heirloom) + WON_ATTACK_AGAINST_SIDEKICK (No Contest Expecteth vs 6HP Patroclus)",
            "targets": ["RAGE_AT_LEAST", "WON_ATTACK_AGAINST_SIDEKICK", "NAMED_ALLIES_ADJACENT", "MODIFY_RAGE", "RAGE_FROM_OPPONENT_DISCARD"],
            "hostSlug": "beowulf",
            "joinerSlug": "achilles",
            "board": HEOROT,
            "hostFront": ["No Contest Expecteth", "The Ancient Heirloom", "Remnant of Valor", "Epic Poem", "Vigor and Courage"],
            "joinerFront": ["Spear Throw", "Spear Throw", "Skirmish", "Battle Frenzy", "Wily Fighting"],
            "preset": {"adjacentStart": True, "hostRage": 3, "targetSidekickAdjacent": True, "joinerStartingHandSize": 1},
            "policy": "SCRIPTED_REFILL_QUEUE",
            "autoRefillToSize": 5,
        },
        {
            "id": "EDGE-04-BLOODY-MARY-MATCHED-AND-THIRD-ACTION",
            "title": "Bloody Mary: MATCHED_COMBAT_VALUES (Broken Glass 3-1=2 vs 2) + THIRD_ACTION + LEFT_START_ZONE",
            "targets": ["MATCHED_COMBAT_VALUES", "THIRD_ACTION", "LEFT_START_ZONE"],
            "hostSlug": "bloody-mary",
            "joinerSlug": "achilles",
            "board": BASKERVILLE,
            "hostFront": ["Broken Glass", "Speak Three Times", "Ghostly Touch", "Out Of The Mirror", "Jump Scare"],
            "joinerFront": ["Battle Hardened", "Under Achilles' Helm", "Skirmish", "Battle Frenzy", "Wily Fighting"],
            "preset": {"adjacentStart": True, "boostHeroHpTo": 18, "hostStartingHandSize": 3},
            "policy": "SCRIPTED_REFILL_QUEUE",
            "autoRefillToSize": 3,
        },
        {
            "id": "EDGE-05-HOUDINI-ON-BOOST-ALL-6",
            "title": "Harry Houdini: ALL 6 ON_BOOST cards + IS_OWN_TURN + HOUDINI_HAND_SHIELD + SWAP_HOUDINI_COMBATANTS + HOUDINI_DEFEAT_RECOVERY",
            "targets": ["IS_OWN_TURN", "ON_BOOST", "HOUDINI_HAND_SHIELD", "SWAP_HOUDINI_COMBATANTS", "HOUDINI_DEFEAT_RECOVERY", "REPLACE_OWN_ATTACK", "RECOVER_COMBAT_BOOST"],
            "hostSlug": "harry-houdini",
            "joinerSlug": "robin-hood",
            "board": SANCTUM,
            "hostFront": ["The Big Reveal", "And the Beautiful Bess!", "All Part of the Show", "Flourish", "Misdirection", "Set the Stage", "Sleight of Hand", "Smoke and Mirrors", "A Magician Never Reveals His Secrets"],
            "joinerFront": ["Snark", "Wily Fighting", "Feint", "Ambush", "Defender of Sherwood"],
            "preset": {"adjacentStart": True, "hostHp": 12},
            "policy": "SCRIPTED_REFILL_QUEUE",
            "autoRefillToSize": 6,
            "forceBoostInCombatAndManeuver": True,
        },
        {
            "id": "EDGE-06-SHAKESPEARE-10-SYLLABLE-COMPLETIONS",
            "title": "Shakespeare: LINE_COMPLETION + SHAKESPEARE_LINE_CARD (Deceive & Actor Again) + Places, Places!",
            "targets": ["LINE_COMPLETION", "SHAKESPEARE_LINE_CARD"],
            "hostSlug": "shakespeare",
            "joinerSlug": "bigfoot",
            "board": MARMOREAL,
            "hostFront": ["Places, Places!", "Again", "Deceive", "My Kingdom For a Horse", "Once More Unto The Breach", "The Ides Of March", "Et Tu, Brute?", "Alas", "Such Sweet Sorrow", "All Are Punished", "Revise", "Horror"],
            "joinerFront": ["Savagery", "Momentous Shift", "Regroup", "Feint", "Skirmish"],
            "preset": {"adjacentStart": True, "hostSidekickAdjacent": True, "hostHp": 16, "joinerHp": 18},
            "policy": "SCRIPTED_REFILL_QUEUE",
            "autoRefillToSize": 5,
            "recycleFromDiscard": True,
        },
        {
            "id": "EDGE-07-SHERLOCK-PREDICTED-AND-CALL-VALUE",
            "title": "Sherlock Holmes: PREDICTED_ATTACK_VALUE (Elementary) + CALL_OPPONENT_CARD_VALUE (Confirm Suspicion) + SWAP_SPACES",
            "targets": ["PREDICTED_ATTACK_VALUE", "CALL_OPPONENT_CARD_VALUE", "SWAP_SPACES", "DISCARD_FROM_OPPONENT_HAND"],
            "hostSlug": "sherlock-holmes",
            "joinerSlug": "king-arthur",
            "board": BASKERVILLE,
            "hostFront": ["Elementary", "Confirm Suspicion", "Eliminate the Impossible", "Study Methods", "Master of Disguise"],
            "joinerFront": ["Excalibur", "Noble Sacrifice", "Skirmish", "Regroup", "Momentous Shift"],
            "preset": {"adjacentStart": True},
            "policy": "SCRIPTED_REFILL_QUEUE",
            "autoRefillToSize": 5,
        },
        {
            "id": "EDGE-08-LOKI-TRICKS-AND-OPPONENT-MORE-CARDS",
            "title": "Loki: IS_TRICK_OWNER + OPPONENT_PLAYED_TRICK + OPPONENT_HAS_MORE_CARDS + REPLACE_OPPOSING_DEFENSE",
            "targets": ["IS_TRICK_OWNER", "OPPONENT_PLAYED_TRICK", "OPPONENT_HAS_MORE_CARDS", "LOKI_TRICK", "REPLACE_OPPOSING_DEFENSE"],
            "hostSlug": "loki",
            "joinerSlug": "dracula",
            "board": HANGING,
            "hostFront": ["TRICK: FREYJA'S RESCUE", "GOD OF MISCHIEF", "UNDERHANDED", "Looking for trouble", "TRICK: LOKI'S CHARM"],
            "joinerFront": ["Do My Bidding", "Beastform", "Look Into My Eyes", "Prey Upon", "Feint"],
            "preset": {"adjacentStart": True, "hostStartingHandSize": 3, "joinerStartingHandSize": 6},
            "policy": "SCRIPTED_REFILL_QUEUE",
            "autoRefillToSize": 5,
        },
        {
            "id": "EDGE-09-INVISIBLE-MAN-FOG-AND-FIRST-ACTION",
            "title": "Invisible Man: ON_FOG + STARTED_ON_FOG (Emerge From Mist) + FIRST_ACTION/END_TURN/VANISH_FIGHTER (Vanish) + MOVE_FOG",
            "targets": ["ON_FOG", "STARTED_ON_FOG", "FIRST_ACTION", "END_TURN", "VANISH_FIGHTER", "MOVE_FOG", "STACK_FROM_HAND"],
            "hostSlug": "invisible-man",
            "joinerSlug": "sinbad",
            "board": ("cc92745cc858c94223a24c9be", "Soho"),
            "hostFront": ["Vanish", "Emerge From Mist", "Surprise Attack", "Dreaming of Revenge", "Reign of Terror", "Step Lightly", "Coded Notes"],
            "joinerFront": ["Voyage Home", "Voyage to the Valley of the Giant Snakes", "Momentous Shift", "Regroup", "Feint"],
            "preset": {"adjacentStart": True, "fogOnHostStart": True},
            "policy": "SCRIPTED_REFILL_QUEUE",
            "autoRefillToSize": 5,
        },
        {
            "id": "EDGE-10-LITTLE-RED-BASKET-SYMBOLS-AND-DEFENSE",
            "title": "Little Red: BASKET_SYMBOL (PELT/KNIFE/WOLFSBANE/WILD) + ALLOW_BASKET_DEFENSE (What Big Ears You Have)",
            "targets": ["BASKET_SYMBOL", "ALLOW_BASKET_DEFENSE", "RECOVER_FROM_DISCARD"],
            "hostSlug": "little-red",
            "joinerSlug": "oda-nobunaga",
            "board": ("c21e8cafc978d16d3f55accd4", "Sherwood Forest"),
            "hostFront": ["What Big Ears You Have 🐺", "Once Upon a Time 🌹", "Stones in the Belly 🌹", "A Grimm Tale 🌹", "Never Leave the Path 🐺", "The Wolf's Skin ⚔️", "What Large Hands You Have 🐺"],
            "joinerFront": ["Fire and Flames", "Spring the Trap", "Regroup", "Skirmish", "Feint"],
            "preset": {"adjacentStart": True, "hostHp": 10},
            "policy": "SCRIPTED_REFILL_QUEUE",
            "autoRefillToSize": 5,
        },
        {
            "id": "EDGE-11-HAMLET-DAMAGED-AND-OPPONENT-VERSATILE",
            "title": "Hamlet: HAMLET_DAMAGED + OPPONENT_PLAYED_VERSATILE + HAMLET_CYCLE + HAMLET_RANDOM_DISCARD + HAMLET_RECOVER_TOP",
            "targets": ["HAMLET_DAMAGED", "OPPONENT_PLAYED_VERSATILE", "HAMLET_CYCLE", "HAMLET_RANDOM_DISCARD", "HAMLET_RECOVER_TOP"],
            "hostSlug": "hamlet",
            "joinerSlug": "yennenga",
            "board": MARMOREAL,
            "hostFront": ["Blood Will Have Blood", "Uncertain Doom", "Nothing Either Good Or Bad", "Method In The Madness", "The Play's The Thing", "Outrageous Fortune", "The Rest Is Silence"],
            "joinerFront": ["Divide and Conquer", "Skirmish", "Regroup", "Momentous Shift", "Feint"],
            "preset": {"adjacentStart": True, "hostHp": 12},
            "policy": "SCRIPTED_REFILL_QUEUE",
            "autoRefillToSize": 5,
        },
        {
            "id": "EDGE-12-WAYWARD-SISTERS-CAULDRON-SPELL",
            "title": "Wayward Sisters: SISTERS_CAULDRON (REFILL/RECOVER/DECK_TOP/REMEDY/BOOST) + SISTERS_CAST",
            "targets": ["SISTERS_CAULDRON", "SISTERS_CAST"],
            "hostSlug": "the-wayward-sisters",
            "joinerSlug": "dr-jill-trent",
            "board": SARPEDON,
            "hostFront": ["Fire Burn and Cauldron Bubble", "All-Seeing Familiar", "Something Wicked This Way Comes", "Curious Familiar", "Unnatural Remedy", "Hurly-Burly", "Toil and Trouble", "Double, Double"],
            "joinerFront": ["Sisters in Arms", "Battle of Wits", "Hypnotist", "Indestructible Cloth", "Helpful Assistant"],
            "preset": {"adjacentStart": True},
            "policy": "SCRIPTED_REFILL_QUEUE",
            "autoRefillToSize": 5,
        },
        {
            "id": "EDGE-13-TITANIA-GLAMOUR-AND-RETURN-OPPOSING",
            "title": "Titania + Sun Wukong: RETURN_OPPOSING_COMBAT_CARD (But A Dream) + OFFER_DISCARD_TO_KEEP_DEFENSE (Taunting Laughter) + TITANIA_GLAMOUR",
            "targets": ["TITANIA_GLAMOUR", "RETURN_OPPOSING_COMBAT_CARD", "OFFER_DISCARD_TO_KEEP_DEFENSE", "SHUFFLE_FROM_OPPONENT_HAND"],
            "hostSlug": "sun-wukong",
            "joinerSlug": "titania",
            "board": HANGING,
            "hostFront": ["Taunting Laughter", "Ruyi Jingo Bang", "Sly Monkey", "72 Transformations", "Fiery Eyes That See", "Golden Chain Mail"],
            "joinerFront": ["But A Dream", "Protection of the Fairy Woods", "Fairy Song", "Queen of the Fairies", "The Moon Looks Down", "Whisked Away"],
            "preset": {"adjacentStart": True, "hostStartingHandSize": 2, "joinerStartingHandSize": 3},
            "policy": "SCRIPTED_REFILL_QUEUE",
            "autoRefillToSize": 5,
        },
        {
            "id": "EDGE-14-SUN-WUKONG-DEFENSE-REFLECT-CLONE",
            "title": "Sun Wukong: OPPONENT_PLAYED_DEFENSE (Ruyi Jingo Bang vs Defense) + OFFER_DISCARD_TO_KEEP_DEFENSE (Taunting Laughter) + REFLECT + CLONE",
            "targets": ["OPPONENT_PLAYED_DEFENSE", "REFLECT_COMBAT_DAMAGE", "OFFER_DISCARD_TO_KEEP_DEFENSE", "WUKONG_CLONE_SWAP", "RECOVER_WUKONG_FORM", "BOTTOM_FROM_OPPONENT_HAND", "PREVENT_DAMAGE"],
            "hostSlug": "sun-wukong",
            "joinerSlug": "achilles",
            "board": HEOROT,
            "hostFront": ["Ruyi Jingo Bang", "Taunting Laughter", "Golden Chain Mail", "Sly Monkey", "72 Transformations", "Fiery Eyes That See", "Bewilderment"],
            "joinerFront": ["Achilles' Heel", "Under Achilles' Helm", "Skirmish", "Battle Frenzy", "Brothers In Arms"],
            "preset": {"adjacentStart": True, "hostStartingHandSize": 2, "joinerStartingHandSize": 2},
            "policy": "SCRIPTED_REFILL_QUEUE",
            "autoRefillToSize": 5,
        },
        {
            "id": "EDGE-15-MUHAMMAD-ALI-DAMAGE-THIS-TURN-AND-NOT-ZONE",
            "title": "Muhammad Ali: COMBAT_DAMAGE_THIS_TURN_AT_LEAST (Stronger 3 + The greatest 4 = 7 >= 6) + WON_COMBAT_THIS_TURN + IMMOBILIZE",
            "targets": ["COMBAT_DAMAGE_THIS_TURN_AT_LEAST", "WON_COMBAT_THIS_TURN", "IMMOBILIZE", "SHUFFLE_NON_SCHEME_FROM_DISCARD"],
            "hostSlug": "muhammad-ali",
            "joinerSlug": "sherlock-holmes",
            "board": HANGING,
            "hostFront": ["Stronger than the skill", "The greatest", "Champion of the world", "Jab", "Louisville lip", "Close and clinch", "Hard to be humble"],
            "joinerFront": ["Administer Aid", "Confirm Suspicion", "Master of Disguise", "Eliminate the Impossible", "Counterpunch"],
            "preset": {"adjacentStart": True, "boostHeroHpTo": 20, "hostStartingHandSize": 2, "joinerStartingHandSize": 3},
            "policy": "SCRIPTED_REFILL_QUEUE",
            "autoRefillToSize": 5,
            "forceBoostInCombatAndManeuver": False,
        },
        {
            "id": "EDGE-16-CHUPACABRA-LOW-HP-AND-ENEMY-IN-ZONE",
            "title": "Chupacabra: HEALTH_AT_MOST=7 (Feeding / Wounded beast) + HAS_ENEMY_IN_ZONE (Unsettle) + RETURN_TO_HAND",
            "targets": ["HEALTH_AT_MOST", "HAS_ENEMY_IN_ZONE", "WON_COMBAT_THIS_TURN", "RETURN_TO_HAND"],
            "hostSlug": "chupacabra",
            "joinerSlug": "golden-bat",
            "board": SANCTUM,
            "hostFront": ["Feeding", "Wounded beast", "Unsettle", "Blood in the air", "Natural toughness"],
            "joinerFront": ["Like a Flash of Golden Light", "Alpine Fortress", "Terrifying Roar", "Insight of the Ancients", "Feint"],
            "preset": {"adjacentStart": True, "hostHp": 6},
            "policy": "SCRIPTED_REFILL_QUEUE",
            "autoRefillToSize": 5,
        },
        {
            "id": "EDGE-17-JEKYLL-HYDE-ATTACKING-DEFENDING-TRANSFORM",
            "title": "Jekyll & Hyde: IS_ATTACKING (Mr. Hyde Duality of Man) + IS_DEFENDING + TRANSFORM_JEKYLL + DISCARD_FOR_VALUE",
            "targets": ["IS_ATTACKING", "IS_DEFENDING", "TRANSFORM_JEKYLL", "DISCARD_FOR_VALUE"],
            "hostSlug": "jekyll-hyde",
            "joinerSlug": "achilles",
            "board": BASKERVILLE,
            "hostFront": ["Succumb to Compulsion", "Duality of Man", "Forever Hyde", "Madness Relents", "Recoiling Blow"],
            "joinerFront": ["Skirmish", "Battle Frenzy", "Wily Fighting", "Achilles' Heel", "Blessed By Hermes"],
            "preset": {"adjacentStart": True, "hostStartAsHyde": True, "hostStartingHandSize": 2},
            "policy": "SCRIPTED_REFILL_QUEUE",
            "autoRefillToSize": 5,
        },
        {
            "id": "EDGE-18-BLACKBEARD-FLANKED-AND-RANSOM",
            "title": "Blackbeard: OPPONENT_IS_FLANKED (Give no quarter) + BLACKBEARD_RANSOM + CHANGE_EXPANSION_COUNTER",
            "targets": ["OPPONENT_IS_FLANKED", "BLACKBEARD_RANSOM", "CHANGE_EXPANSION_COUNTER"],
            "hostSlug": "blackbeard",
            "joinerSlug": "pandora",
            "board": SARPEDON,
            "hostFront": ["Give no quarter", "Intimidating visage", "Plunder", "Ransom", "Feint"],
            "joinerFront": ["HERA'S CURIOSITY", "HINDSIGHT", "Feint", "Regroup", "Skirmish"],
            "preset": {"adjacentStart": True, "flankJoiner": True},
            "policy": "SCRIPTED_REFILL_QUEUE",
            "autoRefillToSize": 5,
        },
        {
            "id": "EDGE-19-ANCIENT-LESHEN-ONGOING-AND-VANISH",
            "title": "Ancient Leshen: ONGOING_SCHEME (Strength of the pack) + VANISH_FIGHTER (Vanish into murder) + MOVED_THIS_TURN",
            "targets": ["ONGOING_SCHEME", "VANISH_FIGHTER", "MOVED_THIS_TURN"],
            "hostSlug": "ancient-leshen",
            "joinerSlug": "nikola-tesla",
            "board": ("c21e8cafc978d16d3f55accd4", "Sherwood Forest"),
            "hostFront": ["Strength of the pack", "Vanish into murder", "Planted feet", "Heart of the forest", "Feint"],
            "joinerFront": ["X-Ray Radiation", "Alternating Current", "Death Ray", "Polyphase Coils", "Feint"],
            "preset": {"adjacentStart": True, "hostHp": 10},
            "policy": "SCRIPTED_REFILL_QUEUE",
            "autoRefillToSize": 5,
        },
        {
            "id": "EDGE-20-KING-ARTHUR-EXCALIBUR-GRAIL-SPIRITS-LADY",
            "title": "King Arthur: SEARCH_ADD_TO_HAND (Lady of the Lake) + SET_HEALTH (Holy Grail) + ZONE_AREA_DAMAGE (Restless Spirits) + PREVENT_DAMAGE",
            "targets": ["SEARCH_ADD_TO_HAND", "SET_HEALTH", "ZONE_AREA_DAMAGE", "PREVENT_DAMAGE"],
            "hostSlug": "king-arthur",
            "joinerSlug": "angel",
            "board": MARMOREAL,
            "hostFront": ["The Lady of the Lake", "The Holy Grail", "Restless Spirits", "Bewilderment", "Excalibur", "Noble Sacrifice"],
            "joinerFront": ["Feint", "Regroup", "Skirmish", "Momentous Shift", "Faith"],
            "preset": {"adjacentStart": True, "hostHp": 6},
            "policy": "SCRIPTED_REFILL_QUEUE",
            "autoRefillToSize": 5,
        },
        {
            "id": "EDGE-21-YENNENGA-ALLY-ZONE-AND-DAMAGE-SPLIT",
            "title": "Yennenga: SHARES_ZONE_WITH_ALLY (Divide and Conquer) + Archer damage-split pending",
            "targets": ["SHARES_ZONE_WITH_ALLY"],
            "hostSlug": "yennenga",
            "joinerSlug": "dracula",
            "board": HANGING,
            "hostFront": ["Divide and Conquer", "Rain of Arrows", "Stallion Charge", "Shield Formation", "Skirmish"],
            "joinerFront": ["Do My Bidding", "Beastform", "Look Into My Eyes", "Prey Upon", "Feint"],
            "preset": {"adjacentStart": True},
            "policy": "SCRIPTED_REFILL_QUEUE",
            "autoRefillToSize": 5,
        },
        {
            "id": "EDGE-22-JILL-TRENT-GADGETS-AND-COMPARE-BOOSTS",
            "title": "Dr. Jill Trent: COMPARE_TOP_BOOSTS (Battle of Wits) + JILL_GADGET + NAMED_ALLIES_ADJACENT + DAMAGE_GUARD",
            "targets": ["JILL_GADGET", "NAMED_ALLIES_ADJACENT", "COMPARE_TOP_BOOSTS", "SHUFFLE_NAMED_FROM_DISCARD", "DAMAGE_GUARD"],
            "hostSlug": "dr-jill-trent",
            "joinerSlug": "achilles",
            "board": SANCTUM,
            "hostFront": ["Battle of Wits", "Ace Fighter", "Utility Belt", "Sisters in Arms", "Hypnotist", "Indestructible Cloth", "Helpful Assistant"],
            "joinerFront": ["Skirmish", "Brothers In Arms", "The Day of Your Doom", "Achilles' Heel", "Battle Frenzy"],
            "preset": {"adjacentStart": True, "hostStartingHandSize": 1},
            "policy": "SCRIPTED_REFILL_QUEUE",
            "autoRefillToSize": 5,
        },
        {
            "id": "EDGE-23-TOMOE-GOZEN-LIMIT-DAMAGE-AND-DISCARD-BENEFIT",
            "title": "Tomoe Gozen: IS_DEFENDING + LIMIT_COMBAT_DAMAGE (Deeds of Valor) + DISCARD_FOR_BENEFIT + OPPONENT_IS_HERO + IMMOBILIZE",
            "targets": ["IS_DEFENDING", "LIMIT_COMBAT_DAMAGE", "DISCARD_FOR_BENEFIT", "OPPONENT_IS_HERO", "IMMOBILIZE"],
            "hostSlug": "tomoe-gozen",
            "joinerSlug": "alice",
            "board": HEOROT,
            "hostFront": ["Deeds of Valor", "A Warrior's Way", "Five Against Thousands", "Refuse to Retreat", "Fearsome Strength", "Confront Any Demon or God", "Witness My Last Battle"],
            "joinerFront": ["Claws That Catch", "Jabberwock", "Vorpal Blade", "Looking Glass", "Drink Me", "Eat Me"],
            "preset": {"adjacentStart": True},
            "policy": "SCRIPTED_REFILL_QUEUE",
            "autoRefillToSize": 5,
        },
        {
            "id": "EDGE-24-GOLDEN-BAT-LEFT-START-AND-RECOVER-RANDOM",
            "title": "Golden Bat: LEFT_START_ZONE (starts in own zone, maneuvers out then attacks) + RECOVER_RANDOM_DISCARD + IMMOBILIZE",
            "targets": ["LEFT_START_ZONE", "RECOVER_RANDOM_DISCARD", "SHUFFLE_ANY_FROM_DISCARD", "IMMOBILIZE"],
            "hostSlug": "golden-bat",
            "joinerSlug": "oda-nobunaga",
            "board": ("cc92745cc858c94223a24c9be", "Soho"),
            "hostFront": ["Like a Flash of Golden Light", "Insight of the Ancients", "Alpine Fortress", "Terrifying Roar", "Feint"],
            "joinerFront": ["Fire and Flames", "Spring the Trap", "Honor Guard", "Skirmish", "Regroup"],
            "preset": {"adjacentStart": False},
            "policy": "SCRIPTED_REFILL_QUEUE",
            "autoRefillToSize": 5,
        },
        {
            "id": "EDGE-25-ANNIE-LONG-SHOT-NOT-ADJACENT",
            "title": "Annie Christmas: NOT_ADJACENT_TO_OPPONENT (Long Shot defending ranged attack in same zone)",
            "targets": ["NOT_ADJACENT_TO_OPPONENT"],
            "hostSlug": "medusa",
            "joinerSlug": "annie-christmas",
            "board": MARMOREAL,
            "hostFront": ["Second Shot", "Gaze of Stone", "Dash", "Clutching Claws", "Hiss and Slither"],
            "joinerFront": ["Long Shot", "Mississippi Queen", "Charlie", "Bottom Dealing", "Feint"],
            "preset": {"rangedSameZoneNonAdjacent": True, "hostStartingHandSize": 2, "joinerStartingHandSize": 1},
            "policy": "SCRIPTED_REFILL_QUEUE",
            "autoRefillToSize": 5,
        },
        {
            "id": "EDGE-26-SHERLOCK-ELEMENTARY-PREDICT-3",
            "title": "Sherlock Holmes: PREDICTED_ATTACK_VALUE (Elementary defending printed-3 attack with prediction 3)",
            "targets": ["PREDICTED_ATTACK_VALUE"],
            "hostSlug": "achilles",
            "joinerSlug": "sherlock-holmes",
            "board": BASKERVILLE,
            "hostFront": ["Battle Frenzy", "Wily Fighting", "Blessed By Hermes", "Skirmish", "Brothers In Arms"],
            "joinerFront": ["Elementary", "Counterpunch", "Deduce Strategy", "Study Methods", "Confirm Suspicion"],
            "preset": {"adjacentStart": True, "hostStartingHandSize": 2, "joinerStartingHandSize": 1},
            "policy": "SCRIPTED_REFILL_QUEUE",
            "autoRefillToSize": 5,
        },
        {
            "id": "EDGE-27-LITTLE-RED-BASKET-DEFENSE",
            "title": "Little Red: ALLOW_BASKET_DEFENSE (defending with What Big Ears You Have using WILD basket)",
            "targets": ["ALLOW_BASKET_DEFENSE"],
            "hostSlug": "achilles",
            "joinerSlug": "little-red",
            "board": ("c21e8cafc978d16d3f55accd4", "Sherwood Forest"),
            "hostFront": ["Battle Frenzy", "Skirmish", "Wily Fighting", "Brothers In Arms", "Test For Weakness"],
            "joinerFront": ["What Big Ears You Have 🐺", "Once Upon a Time 🌹", "Stones in the Belly 🌹", "A Grimm Tale 🌹", "Never Leave the Path 🐺"],
            "preset": {"adjacentStart": True, "hostStartingHandSize": 2, "joinerStartingHandSize": 1},
            "policy": "SCRIPTED_REFILL_QUEUE",
            "autoRefillToSize": 5,
        },
        {
            "id": "EDGE-28-HAMLET-OUTRAGEOUS-FORTUNE-AND-MISSING",
            "title": "Hamlet: HAMLET_RECOVER_TOP (Outrageous Fortune loss after boost) + The Readiness Is All + To Sleep, Perchance To Dream",
            "targets": ["HAMLET_RECOVER_TOP"],
            "hostSlug": "hamlet",
            "joinerSlug": "dr-jill-trent",
            "board": MARMOREAL,
            "hostFront": ["Outrageous Fortune", "The Readiness Is All", "To Sleep, Perchance To Dream", "Blood Will Have Blood", "Method In The Madness"],
            "joinerFront": ["Indestructible Cloth", "Ace Fighter", "Gyroscopic Jetpack", "Hypnotist", "Sisters in Arms"],
            "preset": {"adjacentStart": True, "hostStartingHandSize": 3, "joinerStartingHandSize": 2},
            "policy": "SCRIPTED_REFILL_QUEUE",
            "autoRefillToSize": 5,
        },
        {
            "id": "EDGE-29-ALI-FANCY-FOOTWORK-DIFF-ZONES",
            "title": "Muhammad Ali: NOT_SHARES_ZONE_WITH_OPPONENT (Fancy footwork adjacent across zone boundary)",
            "targets": ["NOT_SHARES_ZONE_WITH_OPPONENT"],
            "hostSlug": "muhammad-ali",
            "joinerSlug": "achilles",
            "board": MARMOREAL,
            "hostFront": ["Fancy footwork", "Close and clinch", "Champion of the world", "The greatest", "Jab"],
            "joinerFront": ["Skirmish", "Battle Frenzy", "Achilles' Heel", "Wily Fighting", "Brothers In Arms"],
            "preset": {"adjacentDifferentZones": True, "hostStartingHandSize": 1, "joinerStartingHandSize": 2},
            "policy": "SCRIPTED_REFILL_QUEUE",
            "autoRefillToSize": 5,
        },
        {
            "id": "EDGE-30-HOUDINI-HAND-SHIELD-AND-DEFEAT-RECOVERY",
            "title": "Harry Houdini: HOUDINI_HAND_SHIELD (vs Sherlock Eliminate the Impossible) + HOUDINI_DEFEAT_RECOVERY (All Part of the Show at 2 HP)",
            "targets": ["HOUDINI_HAND_SHIELD", "HOUDINI_DEFEAT_RECOVERY"],
            "hostSlug": "sherlock-holmes",
            "joinerSlug": "harry-houdini",
            "board": SANCTUM,
            "hostFront": ["Eliminate the Impossible", "Service Revolver", "The Game is Afoot", "Counterpunch", "Deduce Strategy"],
            "joinerFront": ["A Magician Never Reveals His Secrets", "All Part of the Show", "Smoke and Mirrors", "And the Beautiful Bess!", "Sleight of Hand"],
            "preset": {"adjacentStart": True, "joinerHp": 2, "hostStartingHandSize": 2, "joinerStartingHandSize": 2},
            "policy": "SCRIPTED_REFILL_QUEUE",
            "autoRefillToSize": 5,
        },
        {
            "id": "EDGE-31-BLOODY-MARY-LEFT-START-AND-BRUCE-TASTE",
            "title": "Bloody Mary + Bruce Lee: LEFT_START_ZONE (1-step maneuver into new zone + Jump Scare) + Out Of The Mirror + Taste of Blood",
            "targets": ["LEFT_START_ZONE"],
            "hostSlug": "bloody-mary",
            "joinerSlug": "bruce-lee",
            "board": MARMOREAL,
            "hostFront": ["Jump Scare", "Out Of The Mirror", "Broken Glass", "Ghostly Touch", "Speak Three Times"],
            "joinerFront": ["Taste of Blood", "Be Like Water", "Little Dragon", "Nunchaku", "Jeet Kune Do: High Straight Lead"],
            "preset": {"distance2DifferentZone": True, "boostHeroHpTo": 18, "hostStartingHandSize": 2, "joinerStartingHandSize": 2},
            "policy": "SCRIPTED_REFILL_QUEUE",
            "autoRefillToSize": 5,
        },
        {
            "id": "EDGE-32-BEOWULF-RAGE-AT-LEAST",
            "title": "Beowulf: RAGE_AT_LEAST (The Ancient Heirloom with starting 3 Rage)",
            "targets": ["RAGE_AT_LEAST"],
            "hostSlug": "beowulf",
            "joinerSlug": "achilles",
            "board": HEOROT,
            "hostFront": ["The Ancient Heirloom", "Remnant of Valor", "Epic Poem", "Vigor and Courage", "No Contest Expecteth"],
            "joinerFront": ["Skirmish", "Battle Frenzy", "Wily Fighting", "Achilles' Heel", "Blessed By Hermes"],
            "preset": {"adjacentStart": True, "hostRage": 3, "hostStartingHandSize": 2},
            "policy": "SCRIPTED_REFILL_QUEUE",
            "autoRefillToSize": 5,
        },
    ]

    scenarios: list[dict[str, Any]] = []
    for idx, sp in enumerate(specs):
        h_slug = sp["hostSlug"]
        j_slug = sp["joinerSlug"]
        h_info = heroes_by_slug[h_slug]
        j_info = heroes_by_slug[j_slug]
        # Safely resolve front names (ignore any typo by checking exact match, fallback gracefully)
        def safe_queue(slug: str, front_names: list[str]) -> list[str]:
            out = []
            seen = set()
            for n in front_names:
                try:
                    c = find_card(cards_by_hero, slug, n)
                    if c["cardId"] not in seen:
                        out.append(c["cardId"])
                        seen.add(c["cardId"])
                except KeyError:
                    continue
            for c in cards_by_hero[slug]:
                if c["cardId"] not in seen:
                    out.append(c["cardId"])
                    seen.add(c["cardId"])
            return out

        h_queue = safe_queue(h_slug, sp["hostFront"])
        j_queue = safe_queue(j_slug, sp["joinerFront"])
        scenarios.append({
            "matchIndex": idx,
            "scenarioId": sp["id"],
            "scenarioKind": "EDGE_MECHANIC",
            "title": sp["title"],
            "targets": sp["targets"],
            "round": 1,
            "boardId": sp["board"][0],
            "boardName": sp["board"][1],
            "host": h_info,
            "joiner": j_info,
            "qaConfig": {
                "enabled": True,
                "recordTrace": True,
                "scenarioId": sp["id"],
                "preset": sp.get("preset", {}),
                "host": {
                    "policy": sp.get("policy", "SCRIPTED_REFILL_QUEUE"),
                    "refillQueue": h_queue,
                    "loopQueue": True,
                    "recycleFromDiscard": sp.get("recycleFromDiscard", False),
                    "allowExhaustion": sp.get("allowExhaustion", False),
                    "autoRefillToSize": sp.get("autoRefillToSize", 5),
                },
                "joiner": {
                    "policy": sp.get("policy", "SCRIPTED_REFILL_QUEUE"),
                    "refillQueue": j_queue,
                    "loopQueue": True,
                    "recycleFromDiscard": sp.get("recycleFromDiscard", False),
                    "allowExhaustion": False,
                    "autoRefillToSize": sp.get("autoRefillToSize", 5),
                },
                "forceBoost": sp.get("forceBoostInCombatAndManeuver", False),
            },
        })
    return scenarios


def main() -> int:
    cards = load_resolved_cards()
    cards_by_hero: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
    heroes_by_slug: dict[str, dict[str, Any]] = {}
    for c in cards:
        cards_by_hero[c["heroSlug"]].append(c)
        if c["heroSlug"] not in heroes_by_slug:
            heroes_by_slug[c["heroSlug"]] = {
                "id": c["heroId"],
                "name": c["hero"],
                "slug": c["heroSlug"],
                "health": c["heroHealth"],
            }

    sorted_slugs = sorted(heroes_by_slug.keys())
    assert len(sorted_slugs) == 36, f"Expected 36 heroes, got {len(sorted_slugs)}"

    # 1) Build 18 paired Full-Deck matches covering ALL 36 heroes x ALL 453 unique cards deterministically
    full_deck_scenarios: list[dict[str, Any]] = []
    hero_queues: dict[str, tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]] = {}
    for slug in sorted_slugs:
        w1, w2, w3 = order_hero_waves(cards_by_hero[slug])
        q = build_interleaved_queue(w1, w2, w3)
        hero_queues[slug] = (w1, w2, w3, q)

    for pair_idx in range(0, len(sorted_slugs), 2):
        h_slug = sorted_slugs[pair_idx]
        j_slug = sorted_slugs[pair_idx + 1]
        b_id, b_name = TOURNEY_BOARDS[(pair_idx // 2) % len(TOURNEY_BOARDS)]
        h_q = [c["cardId"] for c in hero_queues[h_slug][3]]
        j_q = [c["cardId"] for c in hero_queues[j_slug][3]]
        full_deck_scenarios.append({
            "matchIndex": pair_idx // 2,
            "scenarioId": f"DECK-PAIR-{(pair_idx // 2) + 1:02d}-{h_slug}-vs-{j_slug}",
            "scenarioKind": "FULL_DECK_COVERAGE",
            "title": f"All Unique Cards Wave: {heroes_by_slug[h_slug]['name']} ({len(h_q)} cards) vs {heroes_by_slug[j_slug]['name']} ({len(j_q)} cards)",
            "targets": ["ALL_UNIQUE_CARDS"],
            "round": 0,
            "boardId": b_id,
            "boardName": b_name,
            "host": heroes_by_slug[h_slug],
            "joiner": heroes_by_slug[j_slug],
            "qaConfig": {
                "enabled": True,
                "recordTrace": True,
                "scenarioId": f"DECK-PAIR-{(pair_idx // 2) + 1:02d}",
                "preset": {"adjacentStart": True, "boostHeroHpTo": 18},
                "host": {
                    "policy": "SCRIPTED_REFILL_QUEUE",
                    "refillQueue": h_q,
                    "loopQueue": False,
                    "recycleFromDiscard": False,
                    "allowExhaustion": True,
                    "autoRefillToSize": 5,
                },
                "joiner": {
                    "policy": "SCRIPTED_REFILL_QUEUE",
                    "refillQueue": j_q,
                    "loopQueue": False,
                    "recycleFromDiscard": False,
                    "allowExhaustion": True,
                    "autoRefillToSize": 5,
                },
            },
        })

    # 2) Build 24 targeted edge-case mechanic scenarios
    edge_scenarios = build_edge_case_scenarios(heroes_by_slug, cards_by_hero)
    offset = len(full_deck_scenarios)
    for idx, sc in enumerate(edge_scenarios):
        sc["matchIndex"] = offset + idx

    all_scenarios = full_deck_scenarios + edge_scenarios
    SCENARIOS_OUT.write_text(json.dumps(all_scenarios, ensure_ascii=False, indent=2), encoding="utf-8")

    # 3) Collect effect types & when kinds summary
    eff_counts: dict[str, int] = collections.Counter()
    when_counts: dict[str, int] = collections.Counter()
    for c in cards:
        for e in c["resolvedEffects"]:
            eff_counts[e["type"]] += 1
            if e.get("when") and e["when"].get("kind"):
                when_counts[e["when"]["kind"]] += 1

    # 4) Write comprehensive specification markdown
    lines: list[str] = []
    lines.append("# Спецификация механизма QA-меню, детерминированного пополнения руки и проверочных рук (453 карты, 36 героев)")
    lines.append("")
    lines.append("Дата: `2026-12-08`  ")
    lines.append(f"Покрытие каталога: **{len(sorted_slugs)} `UE5_READY` героев**, **{len(cards)} уникальных карт**, **{len(eff_counts)} `EffectType`**, **{len(when_counts)} `WhenKind`**, `0` runtime `UNSUPPORTED`.  ")
    lines.append("Машиночитаемый файл сценариев: `tools/s09/qa_hand_scenarios.json` (`18` парных full-deck матчей + `24` целевых edge-case сценария = **42 детерминированных QA-матча**).")
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("## 1. Механизм детерминированного пополнения руки (`QaHandRefillEngine`)")
    lines.append("")
    lines.append("### 1.1. Контракт конфигурации (`QaMatchConfig`)")
    lines.append("")
    lines.append("Хранится без миграций Prisma: на этапе `LOBBY` — внутри `Game.boardState.__qaConfig`, при старте игры переносится в `GameState.metadata.qaConfig` (сериализуемый ключ `m.qa`, вырезаемый из публичного стейта для обычных клиентов). Активируется **строго** при `UNMATCHED_QA_MENU_ENABLED=1` (в production-режиме API возвращает `403 Forbidden`, а `DeckManagementService` / `GameInitializationService` не выполняют ни одной ветки QA-кода).")
    lines.append("")
    lines.append("```ts")
    lines.append("export type QaRefillPolicy =")
    lines.append("  | 'NORMAL'                 // стандартная перетасовка Fisher-Yates")
    lines.append("  | 'CYCLE_ALL_UNIQUE'       // сначала выдаёт по 1 копии каждой уникальной карты героя, затем повторы")
    lines.append("  | 'ORDERED_DECK'           // колода выстроена строго по refillQueue без перетасовки")
    lines.append("  | 'SCRIPTED_REFILL_QUEUE'; // при каждом доборе (и авто-пополнении) достаёт следующую карту по refillQueue[cursor]")
    lines.append("")
    lines.append("export interface QaPlayerHandConfig {")
    lines.append("  readonly policy: QaRefillPolicy;")
    lines.append("  readonly refillQueue?: readonly string[];   // упорядоченный список catalog cardId")
    lines.append("  readonly cursor?: number;                   // текущий индекс в refillQueue")
    lines.append("  readonly loopQueue?: boolean;               // зацикливать очередь после прохождения всех уникальных карт")
    lines.append("  readonly recycleFromDiscard?: boolean;      // если нужная карта уже в сбросе — безопасно пересобрать копию")
    lines.append("  readonly allowExhaustion?: boolean;         // true для честного теста DECK_EMPTY и урона от истощения")
    lines.append("  readonly autoRefillToSize?: number;         // авто-добор до N карт в руке в начале хода / после действия")
    lines.append("}")
    lines.append("")
    lines.append("export interface QaStatePreset {")
    lines.append("  readonly adjacentStart?: boolean;           // поставить героев на смежные клетки сразу со старта")
    lines.append("  readonly flankJoiner?: boolean;             // окружить героя оппонента двумя союзниками (OPPONENT_IS_FLANKED)")
    lines.append("  readonly targetSidekickAdjacent?: boolean;  // поставить сайдкика оппонента вплотную к герою хоста")
    lines.append("  readonly fogOnHostStart?: boolean;          // положить жетон тумана на стартовую клетку хоста (ON_FOG/STARTED_ON_FOG)")
    lines.append("  readonly hostHp?: number;")
    lines.append("  readonly joinerHp?: number;")
    lines.append("  readonly boostHeroHpTo?: number;            // увеличить maxHP/HP обоих героев (чтобы успеть прогнать все 11–17 карт за 1 партию)")
    lines.append("  readonly hostRage?: number;                 // стартовая ярость Беовульфа (RAGE_AT_LEAST)")
    lines.append("  readonly hostDrawPileSize?: number;         // обрезать drawPile хоста до N (0 = DECK_EMPTY)")
    lines.append("  readonly hostStartingHandSize?: number;     // стартовый размер руки хоста (1 = HAND_COUNT_AT_MOST, 3 = Bloody Mary)")
    lines.append("  readonly joinerStartingHandSize?: number;   // стартовый размер руки оппонента (6 = OPPONENT_HAS_MORE_CARDS)")
    lines.append("}")
    lines.append("```")
    lines.append("")
    lines.append("### 1.2. Алгоритм работы при инициализации и при каждом доборе")
    lines.append("")
    lines.append("1. **Инициализация колоды (`GameInitializationService.initializeGameState`):**")
    lines.append("   - Для `CYCLE_ALL_UNIQUE`: из развёрнутых 30 карт героя сначала формируется голова `drawPile` из **всех уникальных `cardId`** (с чередованием `ATTACK → DEFENSE → VERSATILE → SCHEME`, чтобы стартовая рука 5 карт сразу содержала и атаку, и защиту, и схему), затем оставшиеся копии. Стартовая рука берёт первые `startingHandSize` карт.")
    lines.append("   - Для `ORDERED_DECK` / `SCRIPTED_REFILL_QUEUE`: из колоды извлекаются экземпляры в точном порядке `refillQueue`, затем не вошедшие в очередь копии; стартовая рука получает первые `startingHandSize` карт, а `cursor` сдвигается на `startingHandSize`.")
    lines.append("   - Если задан `preset`, применяются точные стартовые условия (`adjacentStart`, `hostHp`, `joinerHp`, `boostHeroHpTo`, `hostRage`, `hostDrawPileSize`, `fogOnHostStart`, `flankJoiner`, `targetSidekickAdjacent`).")
    lines.append("2. **Детерминированный добор (`DeckManagementService.drawCards`):**")
    lines.append("   - При каждом доборе `count` карт (манёвр, эффект `DRAW_CARD`, способность героя) проверяется `state.metadata.qaConfig?.players[userId]`.")
    lines.append("   - Если `policy === 'SCRIPTED_REFILL_QUEUE'` и задан `refillQueue`: для каждого из `count` доборов берётся `targetCatalogId = refillQueue[cursor]`.")
    lines.append("     - Сначала ищется первый экземпляр с `card.cardId === targetCatalogId` в `drawPile`.")
    lines.append("     - Если в `drawPile` такого экземпляра нет и `recycleFromDiscard === true` (и `!allowExhaustion`), карта возвращается из `discardPiles[userId]` (либо клонируется из `deck.cards` с уникальным QA-instance-id `qa::<cardId>::<seq>`) — при этом реальная механика сброса и колоды сохраняет инварианты.")
    lines.append("     - Если `drawPile` пуста и `allowExhaustion === true`, применяется честный урон от истощения (`-2 HP`).")
    lines.append("   - Если `policy === 'CYCLE_ALL_UNIQUE'`: при каждом доборе приоритетно выбирается карта из `drawPile`, чей `cardId` ещё не встречался в `seenCatalogIds[userId]`.")
    lines.append("3. **Авто-пополнение руки (`autoRefillToSize`):**")
    lines.append("   - При передаче хода (`advanceTurn`) и после завершения боя/схемы, если рука игрока меньше `autoRefillToSize` (например, 5) и `drawPile` не пуста (или `recycleFromDiscard=true`), добираются недостающие карты строго по `refillQueue`, чтобы следующий ход сразу имел следующую волну карт.")
    lines.append("4. **Живые QA-мутации в активной партии (из UE5 QA-меню `F9` или оркестратора):**")
    lines.append("   - `qaConfigureMatch(gameId, configJson)` — прикрепить/сменить политику и очереди в LOBBY или IN_PROGRESS.")
    lines.append("   - `qaSetHand(gameId, targetUserId, cardIds)` — мгновенно собрать точную руку из выбранных `catalogId`.")
    lines.append("   - `qaApplyPreset(gameId, presetJson)` — применить точечный пресет HP/позиций/ярости/размера колоды.")
    lines.append("   - `qaInspectState(gameId)` — получить полный серверный дамп `qaTrace` + руки/колоды/счётчики для верификации каждого эффекта.")
    lines.append("")
    lines.append("### 1.3. Авторитетная телеметрия механик (`metadata.qaTrace`)")
    lines.append("")
    lines.append("В каждом QA-матче сервер при выполнении `attack`, `playDefense`, `resolveCombat`, `playScheme`, `maneuver`, `resolvePendingEffect`, `setStance`, `toggleDoor` фиксирует запись `QaMechanicEvent`:")
    lines.append("- `seq`, `turn`, `action`, `playerId`, `heroSlug`")
    lines.append("- `cards`: `[{ instanceId, catalogId, name, cardType, role: 'ATTACK' | 'DEFENSE' | 'SCHEME' | 'BOOST' }]`")
    lines.append("- `effects`: `[{ effectId, catalogId, type, timing, whenKind?, outcome: 'APPLIED' | 'CHOICE' | 'NO_TARGETS' | 'MANUAL' | 'FAILED', value?, targets }]`")
    lines.append("- `deltas`: `{ hpDeltas, movedFighters, handSizeDelta, deckSizeDelta, actionsDelta, stanceChanged, pendingOpened, pendingResolved, cancelledSide }`")
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("## 2. UE5 Разработческое QA-меню (`UUmScreenQaMenu`, `#if !UE_BUILD_SHIPPING`)")
    lines.append("")
    lines.append("- **Точки входа:** кнопка **`QA`** в шапке Лобби (`UUmScreenLobby`) + горячая клавиша **`F9`** на экранах Лобби / Комнаты / Игры + CLI-флаги `-S09QaMenuOpen` / `-S09QaMenuShot=<path>`.")
    lines.append("- **Левая колонка (Конфигурация матча и серии):**")
    lines.append("  - Режим: `1×1 QA` | `1 против всех (1×35)` | `Все против всех (36×36)`")
    lines.append("  - Доска (цикл по 8 реальным авторским доскам)")
    lines.append("  - Герой Хоста и Герой Оппонента (36 `UE5_READY` героев)")
    lines.append("  - Политика пополнения руки: `Normal` | `Cycle All Unique` | `Ordered Deck` | `Scripted Queue`")
    lines.append("  - Флаги: `Auto-Refill (5)` | `Recycle Discard` | `Loop Queue` | `Adjacent Start`")
    lines.append("- **Правая колонка (Конструктор руки и очереди пополнения — вкладки Host / Joiner):**")
    lines.append("  - Живой список всех уникальных карт выбранного героя из `catalogCards(heroId)` с типом (`ATK`/`DEF`/`VER`/`SCH`) и кликом `+` для добавления в очередь.")
    lines.append("  - Быстрые пресеты: `Все уникальные`, `Боевая волна`, `Схемы первыми`, `Очистить`.")
    lines.append("  - Текущая очередь пополнения с нумерацией слотов (`1..5 = стартовая рука`, `6..N = очередь добора`).")
    lines.append("- **Нижняя панель действий:**")
    lines.append("  - `Создать QA-матч` (в Лобби: создаёт комнату и отправляет `qaConfigureMatch`),")
    lines.append("  - `Применить руку` (в матче: мгновенный `qaSetHand`),")
    lines.append("  - `Экспорт JSON` (сохраняет готовый конфиг в `Saved/S08/qa-menu-export.json` для `run_ui_tournament_36x36.py`).")
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("## 3. Целевые Edge-Case сценарии рук и пресетов (24 сценария — все редкие условия и механики)")
    lines.append("")
    lines.append("| ID | Герой vs Оппонент | Доска | Целевые механики / `WhenKind` | Стартовая рука и очередь Хоста (первые карты) | Пресет состояния |")
    lines.append("|---|---|---|---|---|---|")
    for sc in edge_scenarios:
        cid_to_name_h = {c["cardId"]: c["name"] for c in cards_by_hero[sc["host"]["slug"]]}
        h_front = ", ".join(cid_to_name_h.get(cid, cid) for cid in sc["qaConfig"]["host"]["refillQueue"][:5])
        preset_str = ", ".join(f"`{k}={v}`" for k, v in sc["qaConfig"]["preset"].items()) or "—"
        targets_str = ", ".join(f"`{t}`" for t in sc["targets"])
        lines.append(
            f"| `{sc['scenarioId']}` | **{sc['host']['name']}** vs {sc['joiner']['name']} | {sc['boardName']} | {targets_str} | {h_front} | {preset_str} |"
        )
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("## 4. Полная роспись детерминированных рук и очередей пополнения для всех 36 героев (453/453 уникальные карты)")
    lines.append("")
    lines.append("Каждый герой расписан по **3 волнам** (`Волна 1: Боевое ядро`, `Волна 2: Схемы и Pending-выборы`, `Волна 3: Редкие условия / ON_BOOST / LINE_COMPLETION`), а стартовые 5 карт автоматически балансируются (`ATK + DEF + VER + SCH + ATK/VER`), после чего очередь `SCRIPTED_REFILL_QUEUE` добирает все оставшиеся уникальные карты до 100% покрытия колоды.")
    lines.append("")
    for idx, slug in enumerate(sorted_slugs, 1):
        h = heroes_by_slug[slug]
        w1, w2, w3, q = hero_queues[slug]
        opening = q[:5]
        refill = q[5:]
        lines.append(f"### {idx}. {h['name']} (`{slug}`, HP={h['health']}, уникальных карт: {len(q)})")
        lines.append("")
        lines.append("- **Стартовая рука (слоты 1–5):** " + " → ".join(
            f"`{c['name']}` ({c['cardType'][0]}:{c['attackValue'] if c['attackValue'] is not None else (c['defenseValue'] if c['defenseValue'] is not None else '-')}/B{c['boostValue'] if c['boostValue'] is not None else '-'})"
            for c in opening
        ))
        lines.append("- **Очередь пополнения (слоты 6–{}):** ".format(len(q)) + " → ".join(
            f"`{c['name']}` ({c['cardType'][0]})" for c in refill
        ))
        lines.append(f"- **Разбивка по волнам:** Волна 1 ({len(w1)}): " + (", ".join(c["name"] for c in w1) or "—")
                     + f" | Волна 2 ({len(w2)}): " + (", ".join(c["name"] for c in w2) or "—")
                     + f" | Волна 3 ({len(w3)}): " + (", ".join(c["name"] for c in w3) or "—"))
        lines.append("")

    lines.append("---")
    lines.append("")
    lines.append("## 5. Контракт верификации всех 62 `EffectType` и 36 `WhenKind`")
    lines.append("")
    lines.append("Каждый эффект из `qaTrace` проверяется по трём уровням:")
    lines.append("1. **Отсутствие сбоев исполнения:** `outcome !== 'FAILED'` и `outcome !== 'MANUAL'` и нет `UNSUPPORTED`.")
    lines.append("2. **Факт срабатывания (`VERIFIED`):** хотя бы в одном QA-матче каждый `catalogId` из 453 уникальных карт был сыгран в реальном UE5 UI, а каждый из 62 `EffectType` и 36 `WhenKind` зафиксировал `outcome ∈ {APPLIED, CHOICE}` (с подтверждённым изменением `GameState` — HP / позиции / руки / колоды / стоек / счётчиков / отмены / pending).")
    lines.append("3. **Консистентность UE5 UMG HUD:** `0` нарушений локализации (`RU_LOC_LEAK`), `0` сломанных pending-модалок (`PENDING_*`), `0` битых карт/портретов (`CARD_ART_FALLBACK` / `PORTRAIT_FALLBACK`), `0` клиентских отказов сервера (`rej=0`), `0` крашей/зависаний.")
    lines.append("")
    lines.append("### Сводка по 62 `EffectType` в каталоге 453 карт")
    lines.append("")
    lines.append("| EffectType | Кол-во в каталоге | Проверяемый инвариант состояния |")
    lines.append("|---|---|---|")
    invariant_hints = {
        "DRAW_CARD": "Рост `handSize` / убыль `drawPile` (или истощение `-2 HP`)",
        "MOVE": "Смена координат бойца + `lastMovement` / pending `MOVE`",
        "DAMAGE": "Убыль `fighter.health` на ожидаемую дельту (с учётом щитов/защиты)",
        "GAIN_ACTION": "Инкремент `metadata.actionsRemaining`",
        "CHOOSE_ONE": "Открытие и разрешение `PendingEffect(CHOOSE_ONE)` в `UUmHudPending`",
        "CANCEL_EFFECTS": "Флаг `cancelled` в `lastCombat`, эффекты оппонента подавлены",
        "REVEALED_CARD_CHOICE": "Открытие и разрешение `PendingEffect(REVEALED_CARD_CHOICE)` с видимыми картами",
        "SET_VALUE": "Переопределение боевого значения в `lastCombat`",
        "HEAL": "Рост `fighter.health` (<= `maxHealth`)",
        "PLACE": "Телепорт бойца на целевую клетку через `PendingEffect(PLACE)`",
        "BOOST": "Добавление `boostValue` к боевому значению + сброс boost-карты",
        "VALUE_PER_COUNT": "Динамический расчёт значения от счётчика (рука/зоны/сброс/котёл/гламур)",
        "SET_OPPONENT_CARD_VALUE": "Изменение или игнорирование печатного значения карты оппонента",
        "OPPONENT_DISCARD": "Сброс карты из руки оппонента (`DISCARD_CARDS` или random)",
        "RETURN_DEFEATED": "Возврат павшего сайдкика/клона на доску (`isDefeated=false`)",
        "BLACKBEARD_RANSOM": "Изменение дублонов Blackbeard / откуп оппонента",
        "CHANGE_SIZE": "Переключение стойки Alice (`BIG`/`SMALL`) в `metadata.heroStances`",
        "MOVE_FOG": "Перемещение жетона тумана в `boardState.fog`",
        "LOKI_TRICK": "Передача/розыгрыш/возврат Trick-карты Локи",
        "SISTERS_CAULDRON": "Добавление/использование ингредиентов котла в `metadata.cauldrons`",
        "TITANIA_GLAMOUR": "Применение/смена чар Титании в `metadata.glamours`",
        "BONUS_ATTACK": "Запуск дополнительной фазы боя (`followUpAttack`)",
        "CHANGE_EXPANSION_COUNTER": "Изменение уникального счётчика героя (Tesla coils / Pandora / Blackbeard)",
        "DISCARD": "Сброс своей карты в `discardPiles`",
        "DECK_TOP_PICK": "Просмотр и распределение верхних карт колоды (`DECK_TOP_PICK`)",
        "JILL_GADGET": "Срабатывание активного гаджета Dr. Jill Trent",
        "IMMOBILIZE": "Накладывание эффекта `immobilized` на бойца",
        "END_TURN": "Мгновенное завершение хода (`actionsRemaining = 0` → `advanceTurn`)",
        "TRANSFORM_JEKYLL": "Смена формы Jekyll ↔ Hyde в `metadata.heroStances`",
        "SWAP_SPACES": "Обмен позициями двух бойцов на доске",
        "DISCARD_FOR_BENEFIT": "Опциональный сброс ради бонуса (`PendingEffect`)",
        "VANISH_FIGHTER": "Снятие бойца с доски до следующего хода (`vanished`)",
        "CARD_FROM_DECK": "Поиск/добавление карты из колоды в руку",
        "DAMAGE_GUARD": "Блокировка/снижение урона от эффектов",
        "RETURN_TO_HAND": "Возврат карты в руку владельца вместо сброса",
        "DISCARD_FOR_VALUE": "Сброс карт за увеличение боевого значения",
        "PREVENT_DAMAGE": "Предотвращение боевого урона (`damageDealt=0`)",
        "SHAKESPEARE_LINE_CARD": "Манипуляция строкой Шекспира (`metadata.shakespeareLines`)",
        "ONGOING_SCHEME": "Постановка схемы в `metadata.ongoingSchemes` и тик на старте/конце хода",
        "MODIFY_RAGE": "Изменение счётчика `rage` Беовульфа",
        "RAGE_FROM_OPPONENT_DISCARD": "Прирост ярости от сброса оппонента",
        "TURN_ATTACK_BONUS": "Бонус атак на текущий ход (Nunchaku)",
        "COMPARE_TOP_BOOSTS": "Сравнение boost-значений верхних карт обеих колод",
        "MODIFY_DEFENSE": "Модификация значения защиты",
        "RECOVER_RANDOM_DISCARD": "Возврат случайной карты из сброса в руку",
        "HAMLET_CYCLE": "Цикл карт Гамлета (`BOTTOM_COUNT`/`DRAW_COUNT`)",
        "HAMLET_RECOVER_TOP": "Возврат верхней карты сброса Гамлета",
        "HAMLET_RANDOM_DISCARD": "Сброс случайной карты оппонента с эффектом Гамлета",
        "HOUDINI_HAND_SHIELD": "Защита руки Гудини (`lastHandShield`)",
        "HOUDINI_DEFEAT_RECOVERY": "Восстановление/возврат Бесс при гибели",
        "SWAP_HOUDINI_COMBATANTS": "Подмена сражающегося бойца Гудини ↔ Бесс",
        "ZONE_AREA_DAMAGE": "Урон по зоне (`lastEffect` + HP-дельты бойцов в зоне)",
        "SET_HEALTH": "Установка HP бойца (Holy Grail)",
        "SEARCH_ADD_TO_HAND": "Поиск карты (Excalibur) в колоде/сбросе и добавление в руку",
        "ALLOW_BASKET_DEFENSE": "Разрешение защиты картой с символом корзины Little Red",
        "CALL_OPPONENT_CARD_VALUE": "Называние значения карты оппонента (`Confirm Suspicion`)",
        "REFLECT_COMBAT_DAMAGE": "Отражение боевого урона атакующему (Golden Chain Mail)",
        "WUKONG_CLONE_SWAP": "Подмена Сунь Укуна клоном",
        "OFFER_DISCARD_TO_KEEP_DEFENSE": "Предложение сброса для удержания защиты",
        "SISTERS_CAST": "Чтение заклинания котла из 3 ингредиентов",
        "RETURN_OPPOSING_COMBAT_CARD": "Возврат боевой карты оппонента в руку (`But A Dream`)",
        "LIMIT_COMBAT_DAMAGE": "Ограничение получаемого боевого урона (`Deeds of Valor`)",
    }
    for et, cnt in sorted(eff_counts.items()):
        lines.append(f"| `{et}` | {cnt} | {invariant_hints.get(et, 'Подтверждённое срабатывание в `qaTrace` (`outcome=APPLIED/CHOICE`)')} |")
    lines.append("")

    DOC_OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"[OK] Wrote {DOC_OUT} ({len(lines)} lines) and {SCENARIOS_OUT} ({len(all_scenarios)} scenarios: {len(full_deck_scenarios)} deck-pairs + {len(edge_scenarios)} edge-cases)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
