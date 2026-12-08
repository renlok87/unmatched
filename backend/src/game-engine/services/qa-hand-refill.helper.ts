import type { Card, CardEffect, DeckState, Fighter, GameState, HandCard, HandZone } from '../models';
import { CardType, EffectType, FighterType } from '../models';
import type {
  QaMatchConfig,
  QaMechanicEffectRecord,
  QaMechanicTraceEntry,
  QaPlayedCardRecord,
  QaPlayerHandConfig,
  QaStatePreset,
} from '../models/qa-config.model';
import { QA_TRACE_MAX_ENTRIES } from '../models/qa-config.model';
import { hasTopology, neighbours, posKey } from '../engine/board-topology';
import type { EffectResult } from '../effects/card-effect-executor.service';

/**
 * Pure deterministic deck arrangement, draw selection, state preset application,
 * and mechanic-trace recording for Developer / QA Match Lab matches.
 *
 * Production guard: every function returns untouched inputs when qaConfig is absent/disabled.
 */

const INTERLEAVE_ORDER: readonly CardType[] = [
  CardType.ATTACK,
  CardType.DEFENSE,
  CardType.VERSATILE,
  CardType.SCHEME,
];

function buildUniqueInterleavedOrder(deckCards: readonly Card[]): Card[] {
  const seen = new Set<string>();
  const unique: Card[] = [];
  const dupes: Card[] = [];
  for (const c of deckCards) {
    if (!seen.has(c.cardId)) {
      seen.add(c.cardId);
      unique.push(c);
    } else {
      dupes.push(c);
    }
  }
  const buckets = new Map<CardType, Card[]>();
  for (const ct of INTERLEAVE_ORDER) buckets.set(ct, []);
  const other: Card[] = [];
  for (const c of unique) {
    const b = buckets.get(c.cardType);
    if (b) b.push(c);
    else other.push(c);
  }
  const ordered: Card[] = [];
  let progressed = true;
  while (progressed) {
    progressed = false;
    for (const ct of INTERLEAVE_ORDER) {
      const b = buckets.get(ct)!;
      if (b.length > 0) {
        ordered.push(b.shift()!);
        progressed = true;
      }
    }
  }
  return [...ordered, ...other, ...dupes];
}

export function arrangeInitialDeckForQa(
  deckCards: readonly Card[],
  playerCfg: QaPlayerHandConfig | undefined,
  startingHandSize: number,
): {
  hand: HandCard[];
  drawPile: Card[];
  updatedConfig: QaPlayerHandConfig | undefined;
} | null {
  if (!playerCfg || playerCfg.policy === 'NORMAL') return null;

  let ordered: Card[];
  let cursor = playerCfg.cursor ?? 0;

  if (playerCfg.policy === 'CYCLE_ALL_UNIQUE') {
    ordered = buildUniqueInterleavedOrder(deckCards);
  } else {
    // ORDERED_DECK or SCRIPTED_REFILL_QUEUE
    const pool = [...deckCards];
    const picked: Card[] = [];
    const queue = playerCfg.refillQueue ?? [];
    for (const targetCatalogId of queue) {
      const idx = pool.findIndex((c) => c.cardId === targetCatalogId);
      if (idx !== -1) {
        picked.push(pool.splice(idx, 1)[0]);
      }
    }
    ordered = [...picked, ...buildUniqueInterleavedOrder(pool)];
  }

  const clampedStart = Math.max(0, Math.min(startingHandSize, ordered.length));
  const hand = ordered.slice(0, clampedStart).map((c) => ({ ...c, isVisible: false }));
  const drawPile = ordered.slice(clampedStart);

  if (playerCfg.policy === 'SCRIPTED_REFILL_QUEUE' && (playerCfg.refillQueue?.length ?? 0) > 0) {
    cursor = clampedStart;
    if (playerCfg.loopQueue && cursor >= (playerCfg.refillQueue?.length ?? 0)) {
      cursor = cursor % playerCfg.refillQueue!.length;
    }
  }

  const seenCatalogIds = Array.from(
    new Set([...(playerCfg.seenCatalogIds ?? []), ...hand.map((c) => c.cardId)]),
  );

  return {
    hand,
    drawPile,
    updatedConfig: {
      ...playerCfg,
      cursor,
      seenCatalogIds,
    },
  };
}

export interface QaDrawSelectionResult {
  readonly drawn: readonly Card[];
  readonly nextDrawPile: readonly Card[];
  readonly nextDiscardPile: readonly Card[];
  readonly nextQaConfig: QaMatchConfig;
}

export function selectQaDrawCards(
  state: GameState,
  userId: string,
  count: number,
): QaDrawSelectionResult | null {
  const qa = state.metadata.qaConfig;
  if (!qa?.enabled) return null;
  const playerCfg = qa.players?.[userId];
  if (!playerCfg || playerCfg.policy === 'NORMAL' || playerCfg.policy === 'ORDERED_DECK') {
    return null;
  }

  const deck = state.decks[userId];
  if (!deck) return null;

  const drawPile = [...deck.drawPile];
  const discardPile = [...(state.discardPiles[userId] ?? [])];
  const drawn: Card[] = [];
  const seen = new Set<string>(playerCfg.seenCatalogIds ?? []);
  let cursor = playerCfg.cursor ?? 0;
  let recycleSeq = qa.recycleSeq ?? 0;

  const takeCount = Math.max(0, count);
  for (let i = 0; i < takeCount; i++) {
    let picked: Card | undefined;

    if (playerCfg.policy === 'CYCLE_ALL_UNIQUE') {
      const unseenIdx = drawPile.findIndex((c) => !seen.has(c.cardId));
      if (unseenIdx !== -1) {
        picked = drawPile.splice(unseenIdx, 1)[0];
      } else if (drawPile.length > 0) {
        picked = drawPile.shift();
      }
    } else if (playerCfg.policy === 'SCRIPTED_REFILL_QUEUE') {
      const queue = playerCfg.refillQueue ?? [];
      if (queue.length > 0) {
        if (cursor >= queue.length) {
          if (playerCfg.loopQueue) cursor = 0;
        }
        const targetId = cursor < queue.length ? queue[cursor] : undefined;
        if (targetId) {
          cursor += 1;
          if (playerCfg.loopQueue && cursor >= queue.length) {
            cursor = 0;
          }
          const idx = drawPile.findIndex((c) => c.cardId === targetId);
          if (idx !== -1) {
            picked = drawPile.splice(idx, 1)[0];
          } else if (playerCfg.recycleFromDiscard && !playerCfg.allowExhaustion) {
            // Pull matching card from discard or clone from deck template with unique QA instance id.
            const dIdx = discardPile.findIndex((c) => c.cardId === targetId);
            if (dIdx !== -1) {
              picked = discardPile.splice(dIdx, 1)[0];
            } else {
              const tpl = deck.cards.find((c) => c.cardId === targetId);
              if (tpl) {
                recycleSeq += 1;
                picked = { ...tpl, id: `qa::${tpl.cardId}::${recycleSeq}` };
              }
            }
          }
        }
      }
      if (!picked && drawPile.length > 0) {
        picked = drawPile.shift();
      }
    }

    if (!picked) {
      // Stop early so DeckManagementService applies honest exhaustion damage when drawPile is empty.
      break;
    }
    seen.add(picked.cardId);
    drawn.push(picked);
  }

  const nextPlayerCfg: QaPlayerHandConfig = {
    ...playerCfg,
    cursor,
    seenCatalogIds: Array.from(seen),
  };

  return {
    drawn,
    nextDrawPile: drawPile,
    nextDiscardPile: discardPile,
    nextQaConfig: {
      ...qa,
      recycleSeq,
      players: {
        ...(qa.players ?? {}),
        [userId]: nextPlayerCfg,
      },
    },
  };
}

/**
 * Optional turn-start hand top-up when autoRefillToSize is configured in QA mode.
 * Never deals exhaustion damage; respects allowExhaustion by not recycling when true.
 */
export function applyQaAutoRefill(state: GameState, userId: string): GameState {
  const qa = state.metadata.qaConfig;
  if (!qa?.enabled) return state;
  const playerCfg = qa.players?.[userId];
  if (!playerCfg || !playerCfg.autoRefillToSize || playerCfg.autoRefillToSize <= 0) return state;

  const handZone = state.handZones[userId];
  const deck = state.decks[userId];
  if (!handZone || !deck) return state;

  const targetSize = Math.min(playerCfg.autoRefillToSize, handZone.maxSize || 7);
  const deficit = targetSize - handZone.cards.length;
  if (deficit <= 0) return state;

  if (deck.drawPile.length === 0 && (!playerCfg.recycleFromDiscard || playerCfg.allowExhaustion)) {
    return state;
  }

  const sel = selectQaDrawCards(state, userId, deficit);
  if (!sel || sel.drawn.length === 0) return state;

  const nextDeck: DeckState = {
    ...deck,
    drawPile: sel.nextDrawPile,
    topCard: sel.nextDrawPile[0],
  };
  const nextHand: HandZone = {
    ...handZone,
    cards: [...handZone.cards, ...sel.drawn.map((c) => ({ ...c, isVisible: true }))],
  };

  return {
    ...state,
    decks: { ...state.decks, [userId]: nextDeck },
    discardPiles: { ...state.discardPiles, [userId]: sel.nextDiscardPile },
    handZones: { ...state.handZones, [userId]: nextHand },
    metadata: {
      ...state.metadata,
      qaConfig: sel.nextQaConfig,
    },
  };
}

function getPassableNeighbours(
  state: GameState,
  pos: { x: number; y: number },
  occupied: ReadonlySet<string>,
): { x: number; y: number }[] {
  const board = state.boardState;
  const raw = hasTopology(board)
    ? neighbours(board, pos)
    : [
        { x: pos.x + 1, y: pos.y },
        { x: pos.x - 1, y: pos.y },
        { x: pos.x, y: pos.y + 1 },
        { x: pos.x, y: pos.y - 1 },
      ];
  return raw.filter((c) => {
    if (c.x < 0 || c.y < 0 || c.x >= board.width || c.y >= board.height) return false;
    if (occupied.has(posKey(c))) return false;
    const cell = board.cells[c.y]?.[c.x];
    if (!cell) return false;
    return cell.type !== 'wall' && cell.type !== 'obstacle' && !(cell.type === 'door' && cell.isOpen === false);
  });
}

/**
 * Applies controlled QA state presets (adjacent start, HP adjustments, rage, fog, deck trim, flank).
 */
export function applyQaStatePreset(
  state: GameState,
  preset: QaStatePreset | undefined,
  hostUserId: string,
  joinerUserId: string,
): GameState {
  if (!preset) return state;

  let fighters: Fighter[] = state.fighters.map((f) => ({ ...f, effects: [...f.effects] }));
  let players = state.players.map((p) => ({ ...p }));
  const decks: Record<string, DeckState> = { ...state.decks };
  const handZones: Record<string, HandZone> = { ...state.handZones };
  let boardState = state.boardState;
  let startedOnFog = state.metadata.startedOnFog;

  // 1) Boost hero HP ceiling if requested (for full-deck coverage runs)
  if (preset.boostHeroHpTo && preset.boostHeroHpTo > 0) {
    fighters = fighters.map((f) =>
      f.type === FighterType.HERO && !f.isDefeated
        ? {
            ...f,
            maxHealth: Math.max(f.maxHealth, preset.boostHeroHpTo!),
            health: Math.max(f.health, preset.boostHeroHpTo!),
          }
        : f,
    );
  }

  // 2) Exact hostHp / joinerHp
  if (typeof preset.hostHp === 'number' && preset.hostHp > 0) {
    fighters = fighters.map((f) =>
      f.ownerId === hostUserId && f.type === FighterType.HERO && !f.isDefeated
        ? { ...f, maxHealth: Math.max(f.maxHealth, preset.hostHp!), health: preset.hostHp! }
        : f,
    );
  }
  if (typeof preset.joinerHp === 'number' && preset.joinerHp > 0) {
    fighters = fighters.map((f) =>
      f.ownerId === joinerUserId && f.type === FighterType.HERO && !f.isDefeated
        ? { ...f, maxHealth: Math.max(f.maxHealth, preset.joinerHp!), health: preset.joinerHp! }
        : f,
    );
  }

  // Sync player summary HP
  players = players.map((p) => {
    const hero = fighters.find((f) => f.ownerId === p.userId && f.type === FighterType.HERO);
    return hero ? { ...p, health: hero.health, maxHealth: hero.maxHealth } : p;
  });

  // 3) Host rage preset (Beowulf) & Jekyll/Hyde starting form
  if (typeof preset.hostRage === 'number' && preset.hostRage >= 0) {
    fighters = fighters.map((f) => {
      if (f.ownerId === hostUserId && f.heroSlug === 'beowulf' && f.type === FighterType.HERO) {
        const rest = f.effects.filter((e) => e.type !== 'rage');
        return {
          ...f,
          effects: [...rest, { type: 'rage', value: preset.hostRage!, duration: 'permanent' as const, source: 'beowulf' }],
        };
      }
      return f;
    });
  }
  if (preset.hostStartAsHyde) {
    fighters = fighters.map((f) =>
      f.ownerId === hostUserId && f.heroSlug === 'jekyll-hyde' && f.type === FighterType.HERO
        ? { ...f, name: 'Mr. Hyde' }
        : f,
    );
  }

  // 4) Adjacent / different-zone / ranged-non-adjacent / flank / sidekick positioning
  const hostHero = fighters.find((f) => f.ownerId === hostUserId && f.type === FighterType.HERO && !f.isDefeated);
  const joinerHero = fighters.find((f) => f.ownerId === joinerUserId && f.type === FighterType.HERO && !f.isDefeated);

  const isPassableCell = (x: number, y: number): boolean => {
    const cell = boardState.cells[y]?.[x];
    if (!cell) return false;
    return cell.type !== 'wall' && cell.type !== 'obstacle' && !(cell.type === 'door' && cell.isOpen === false);
  };

  if (preset.adjacentDifferentZones && hostHero && joinerHero) {
    const otherOcc = new Set<string>(
      fighters
        .filter((f) => !f.isDefeated && f.id !== hostHero.id && f.id !== joinerHero.id)
        .flatMap((f) => [posKey(f.position), ...(f.secondaryPosition ? [posKey(f.secondaryPosition)] : [])]),
    );
    let placedPair: [{ x: number; y: number }, { x: number; y: number }] | null = null;
    outerDiff: for (let y = 0; y < boardState.height; y++) {
      for (let x = 0; x < boardState.width; x++) {
        if (!isPassableCell(x, y) || otherOcc.has(`${x}:${y}`)) continue;
        const aZones = boardState.cells[y][x]?.zones ?? [];
        if (!aZones.length) continue;
        for (const nb of getPassableNeighbours(state, { x, y }, otherOcc)) {
          const bZones = boardState.cells[nb.y]?.[nb.x]?.zones ?? [];
          if (bZones.length > 0 && aZones.every((z) => !bZones.includes(z))) {
            placedPair = [{ x, y }, nb];
            break outerDiff;
          }
        }
      }
    }
    if (placedPair) {
      const [hPos, jPos] = placedPair;
      fighters = fighters.map((f) => {
        if (f.id === hostHero.id) return { ...f, position: hPos };
        if (f.id === joinerHero.id) return { ...f, position: jPos };
        return f;
      });
    }
  } else if (preset.distance2DifferentZone && hostHero && joinerHero) {
    const otherOcc = new Set<string>(
      fighters
        .filter((f) => !f.isDefeated && f.id !== hostHero.id && f.id !== joinerHero.id)
        .flatMap((f) => [posKey(f.position), ...(f.secondaryPosition ? [posKey(f.secondaryPosition)] : [])]),
    );
    let placedPair: [{ x: number; y: number }, { x: number; y: number }] | null = null;
    outerDist2: for (let y = 0; y < boardState.height; y++) {
      for (let x = 0; x < boardState.width; x++) {
        if (!isPassableCell(x, y) || otherOcc.has(`${x}:${y}`)) continue;
        const aZones = boardState.cells[y][x]?.zones ?? [];
        if (!aZones.length) continue;
        const aNbs = getPassableNeighbours(state, { x, y }, otherOcc);
        const aNbKeys = new Set(aNbs.map(posKey));
        for (const b of aNbs) {
          const bZones = boardState.cells[b.y]?.[b.x]?.zones ?? [];
          if (!bZones.length || !aZones.every((z) => !bZones.includes(z))) continue;
          for (const c of getPassableNeighbours(state, b, otherOcc)) {
            if ((c.x === x && c.y === y) || aNbKeys.has(posKey(c))) continue;
            placedPair = [{ x, y }, c];
            break outerDist2;
          }
        }
      }
    }
    if (placedPair) {
      const [hPos, jPos] = placedPair;
      fighters = fighters.map((f) => {
        if (f.id === hostHero.id) return { ...f, position: hPos };
        if (f.id === joinerHero.id) return { ...f, position: jPos };
        return f;
      });
    }
  } else if (preset.rangedSameZoneNonAdjacent && hostHero && joinerHero) {
    const otherOcc = new Set<string>(
      fighters
        .filter((f) => !f.isDefeated && f.id !== hostHero.id && f.id !== joinerHero.id)
        .flatMap((f) => [posKey(f.position), ...(f.secondaryPosition ? [posKey(f.secondaryPosition)] : [])]),
    );
    const emptyOcc = new Set<string>();
    let placedPair: [{ x: number; y: number }, { x: number; y: number }] | null = null;
    outerRanged: for (let y = 0; y < boardState.height; y++) {
      for (let x = 0; x < boardState.width; x++) {
        if (!isPassableCell(x, y) || otherOcc.has(`${x}:${y}`)) continue;
        const aZones = boardState.cells[y][x]?.zones ?? [];
        if (!aZones.length) continue;
        const adjKeys = new Set(getPassableNeighbours(state, { x, y }, emptyOcc).map(posKey));
        for (let y2 = 0; y2 < boardState.height; y2++) {
          for (let x2 = 0; x2 < boardState.width; x2++) {
            if ((x2 === x && y2 === y) || !isPassableCell(x2, y2) || otherOcc.has(`${x2}:${y2}`)) continue;
            if (adjKeys.has(`${x2}:${y2}`)) continue;
            const bZones = boardState.cells[y2][x2]?.zones ?? [];
            if (aZones.some((z) => bZones.includes(z))) {
              placedPair = [{ x, y }, { x: x2, y: y2 }];
              break outerRanged;
            }
          }
        }
      }
    }
    if (placedPair) {
      const [hPos, jPos] = placedPair;
      fighters = fighters.map((f) => {
        if (f.id === hostHero.id) return { ...f, position: hPos };
        if (f.id === joinerHero.id) return { ...f, position: jPos };
        return f;
      });
    }
  } else if ((preset.adjacentStart || preset.flankJoiner || preset.targetSidekickAdjacent || preset.hostSidekickAdjacent) && hostHero && joinerHero) {
    const occupied = new Set<string>(
      fighters
        .filter((f) => !f.isDefeated && f.id !== joinerHero.id)
        .flatMap((f) => [posKey(f.position), ...(f.secondaryPosition ? [posKey(f.secondaryPosition)] : [])]),
    );
    const nbs = getPassableNeighbours(state, hostHero.position, occupied);
    if (nbs.length > 0) {
      const targetPos = nbs[0];
      const idx = fighters.findIndex((f) => f.id === joinerHero.id);
      if (idx !== -1) {
        let secPos = fighters[idx].secondaryPosition;
        if (fighters[idx].isLarge) {
          const occ2 = new Set(occupied);
          occ2.add(posKey(targetPos));
          const secNbs = getPassableNeighbours(state, targetPos, occ2);
          secPos = secNbs[0] ?? secPos;
        }
        fighters[idx] = { ...fighters[idx], position: targetPos, ...(secPos ? { secondaryPosition: secPos } : {}) };
        occupied.add(posKey(targetPos));
        if (secPos) occupied.add(posKey(secPos));
      }

      if (preset.targetSidekickAdjacent) {
        const jSidekick = fighters.find((f) => f.ownerId === joinerUserId && f.type === FighterType.MINION && !f.isDefeated);
        if (jSidekick) {
          const sNbs = getPassableNeighbours(state, hostHero.position, occupied);
          if (sNbs.length > 0) {
            const sIdx = fighters.findIndex((f) => f.id === jSidekick.id);
            fighters[sIdx] = { ...fighters[sIdx], position: sNbs[0] };
            occupied.add(posKey(sNbs[0]));
          }
        }
      }

      if (preset.flankJoiner || preset.hostSidekickAdjacent) {
        const jPos = fighters.find((f) => f.id === joinerHero.id)!.position;
        const hAlly = fighters.find((f) => f.ownerId === hostUserId && f.id !== hostHero.id && !f.isDefeated);
        if (hAlly) {
          const fNbs = getPassableNeighbours(state, jPos, occupied);
          if (fNbs.length > 0) {
            const aIdx = fighters.findIndex((f) => f.id === hAlly.id);
            fighters[aIdx] = { ...fighters[aIdx], position: fNbs[0] };
            occupied.add(posKey(fNbs[0]));
          }
        }
      }
    }
  }

  // 5) Fog on host start (Invisible Man)
  if (preset.fogOnHostStart && hostHero) {
    const k = posKey(hostHero.position);
    boardState = {
      ...boardState,
      fog: { ...boardState.fog, [k]: true },
    };
    startedOnFog = true;
  }

  // 6) Starting hand size override (trim or top-up from drawPile BEFORE drawPileSize trim!)
  const adjustHandSize = (uid: string, desired: number | undefined) => {
    if (typeof desired !== 'number' || desired < 0 || !handZones[uid] || !decks[uid]) return;
    const hz = handZones[uid];
    const dk = decks[uid];
    if (hz.cards.length > desired) {
      const kept = hz.cards.slice(0, desired);
      const returned = hz.cards.slice(desired);
      handZones[uid] = { ...hz, cards: kept };
      const nextPile = [...returned, ...dk.drawPile];
      decks[uid] = { ...dk, drawPile: nextPile, topCard: nextPile[0] };
    } else if (hz.cards.length < desired && dk.drawPile.length > 0) {
      const need = Math.min(desired - hz.cards.length, dk.drawPile.length);
      const extra = dk.drawPile.slice(0, need).map((c) => ({ ...c, isVisible: false }));
      const nextPile = dk.drawPile.slice(need);
      handZones[uid] = { ...hz, cards: [...hz.cards, ...extra] };
      decks[uid] = { ...dk, drawPile: nextPile, topCard: nextPile[0] };
    }
  };
  adjustHandSize(hostUserId, preset.hostStartingHandSize);
  adjustHandSize(joinerUserId, preset.joinerStartingHandSize);

  // 7) Host draw pile trim (e.g. hostDrawPileSize = 0 for DECK_EMPTY) — runs AFTER hand size adjustment
  if (typeof preset.hostDrawPileSize === 'number' && preset.hostDrawPileSize >= 0 && decks[hostUserId]) {
    const trimmed = decks[hostUserId].drawPile.slice(0, preset.hostDrawPileSize);
    decks[hostUserId] = {
      ...decks[hostUserId],
      drawPile: trimmed,
      topCard: trimmed[0],
    };
  }

  // Refresh turnStartPositions to match preset placement
  const turnStartPositions = Object.fromEntries(
    fighters.map((f) => [f.id, { x: f.position.x, y: f.position.y }]),
  );

  return {
    ...state,
    players,
    fighters,
    decks,
    handZones,
    boardState,
    metadata: {
      ...state.metadata,
      turnStartPositions,
      ...(startedOnFog !== undefined ? { startedOnFog } : {}),
    },
  };
}

function mapEffectResultOutcome(r: EffectResult): QaMechanicEffectRecord['outcome'] {
  if (r.manual) return 'MANUAL';
  if (!r.success) {
    const msg = (r.message ?? '').toLowerCase();
    return msg.includes('no valid target') ||
      msg.includes('подходящих') ||
      msg.includes('нет целей') ||
      msg.includes('не найдено') ||
      msg.includes('нет карт')
      ? 'NO_TARGETS'
      : 'FAILED';
  }
  if (r.source?.opened?.length) return 'CHOICE';
  return 'APPLIED';
}

/**
 * Records authoritative mechanic telemetry into metadata.qaTrace ONLY when qaConfig.recordTrace is true.
 */
export function recordQaMechanicTrace(
  before: GameState,
  after: GameState,
  action: string,
  userId: string,
  actionMetadata?: Record<string, unknown>,
): GameState {
  if (!after.metadata.qaConfig?.enabled || !after.metadata.qaConfig?.recordTrace) {
    return after;
  }

  // 1) Collect cards played / committed during this transition
  const cardsPlayed: QaPlayedCardRecord[] = [];
  const seenInst = new Set<string>();
  const addCard = (card: Card | undefined, role: QaPlayedCardRecord['role']) => {
    if (!card || seenInst.has(card.id)) return;
    seenInst.add(card.id);
    cardsPlayed.push({
      instanceId: card.id,
      catalogId: card.cardId,
      name: card.nameEn ?? card.name,
      cardType: card.cardType,
      role,
    });
  };

  for (const p of after.players) {
    const beforeIds = new Set((before.discardPiles[p.userId] ?? []).map((c) => c.id));
    for (const c of after.discardPiles[p.userId] ?? []) {
      if (!beforeIds.has(c.id)) {
        const role: QaPlayedCardRecord['role'] =
          action === 'attack'
            ? c.id === after.metadata.combatInfo?.cardBoostCardId || c.id === after.metadata.combatInfo?.abilityBoostCardId
              ? 'BOOST'
              : 'ATTACK'
            : action === 'playDefense'
              ? 'DEFENSE'
              : action === 'playScheme'
                ? 'SCHEME'
                : action === 'maneuver'
                  ? 'BOOST'
                  : 'DISCARD';
        addCard(c, role);
      }
    }
    const beforeOg = new Set((before.metadata.ongoingSchemes?.[p.userId] ?? []).map((c) => c.id));
    for (const c of after.metadata.ongoingSchemes?.[p.userId] ?? []) {
      if (!beforeOg.has(c.id)) addCard(c, 'SCHEME');
    }
    const beforeSl = new Set((before.metadata.shakespeareLines?.[p.userId] ?? []).map((c) => c.id));
    for (const c of after.metadata.shakespeareLines?.[p.userId] ?? []) {
      if (!beforeSl.has(c.id)) addCard(c, action === 'playDefense' ? 'DEFENSE' : 'ATTACK');
    }
    const beforeCaul = new Set((before.metadata.cauldrons?.[p.userId] ?? []).map((c) => c.id));
    for (const c of after.metadata.cauldrons?.[p.userId] ?? []) {
      if (!beforeCaul.has(c.id)) addCard(c, action === 'playDefense' ? 'DEFENSE' : 'ATTACK');
    }
  }

  // Lookup deck templates by effectId (for resolving pending-suffixed effectIds & whenKinds)
  const effectMetaById = new Map<string, { effect: CardEffect; card: Card }>();
  for (const dk of Object.values(after.decks)) {
    for (const c of dk.cards) {
      for (const ef of c.effects ?? []) {
        effectMetaById.set(ef.id, { effect: ef, card: c });
      }
    }
  }
  const lookupEffectMeta = (effectId: string): { effect: CardEffect; card: Card } | undefined => {
    const direct = effectMetaById.get(effectId);
    if (direct) return direct;
    const stripped = effectId
      .replace(/:effect:.*$/, '')
      .replace(/-s\d+-p\d+(-shield)?$/, '')
      .replace(/-s\d+$/, '')
      .replace(/-boost-\d+$/, '');
    return effectMetaById.get(stripped);
  };

  // 2) Collect authoritative effects fired (step collector + lastCombat + actionMetadata + special passives)
  const effects: QaMechanicEffectRecord[] = [];
  const seenEff = new Set<string>();
  const pushUniqueEffect = (rec: QaMechanicEffectRecord) => {
    const k = `${rec.effectId}:${rec.type}:${rec.outcome}`;
    if (seenEff.has(k)) return;
    seenEff.add(k);
    effects.push(rec);
  };

  // 2a) Drain transient qaStepEffects captured directly inside CardEffectExecutor.applyOneEffect
  // (covers ON_BOOST, LINE_COMPLETION, TURN_START, TURN_END, ON_REVEAL, DURING_COMBAT, AFTER_COMBAT, CHOOSE_ONE)
  for (const stepRec of after.metadata.qaStepEffects ?? []) {
    pushUniqueEffect(stepRec);
  }

  // 2b) Authoritative lastCombat.appliedEffects
  const lc = after.metadata.lastCombat;
  if (lc && lc.seq === after.sequenceNumber) {
    for (const e of lc.appliedEffects) {
      const meta = lookupEffectMeta(e.effectId);
      pushUniqueEffect({
        effectId: e.effectId,
        catalogId: e.source.catalogId || meta?.card.cardId || '',
        cardName: e.source.name || (meta ? (meta.card.nameEn ?? meta.card.name) : ''),
        type: e.kind,
        timing: e.timing,
        ...(meta?.effect.when?.kind ? { whenKind: meta.effect.when.kind } : {}),
        outcome: e.outcome,
        ...(e.value !== undefined ? { value: e.value } : {}),
        targets: e.targets,
        ...(e.hidden?.note ? { note: e.hidden.note } : {}),
      });
    }
  }

  // 2c) actionMetadata.appliedEffects (with effectId suffix resolution so no UNKNOWN leaks)
  const metaEffects = actionMetadata?.appliedEffects;
  if (Array.isArray(metaEffects)) {
    for (const raw of metaEffects as readonly EffectResult[]) {
      if (!raw || typeof raw !== 'object') continue;
      const meta = lookupEffectMeta(raw.effectId);
      const resolvedType = raw.source?.kind ?? meta?.effect.type ?? 'RESOLVED_PENDING';
      pushUniqueEffect({
        effectId: raw.effectId,
        catalogId: raw.source?.catalogId || meta?.card.cardId || '',
        cardName: raw.source?.cardName || (meta ? (meta.card.nameEn ?? meta.card.name) : ''),
        type: resolvedType,
        timing: meta?.effect.timing ?? (action === 'playScheme' ? 'ON_PLAY' : action === 'maneuver' ? 'ON_BOOST' : 'RESOLVED'),
        ...(meta?.effect.when?.kind ? { whenKind: meta.effect.when.kind } : {}),
        outcome: mapEffectResultOutcome(raw),
        ...(raw.valueApplied !== undefined ? { value: raw.valueApplied } : {}),
        targets: raw.targetIds ?? [],
        ...(raw.message ? { note: raw.message } : {}),
      });
    }
  }

  // 2d) Authoritative special reactive/passive effects that bypass CardEffectExecutor.applyOneEffect:
  //   - ALLOW_BASKET_DEFENSE: Little Red defending with an attack card using her basket symbol
  if (action === 'playDefense' && after.metadata.combatInfo?.defenderCardId) {
    const defId = after.metadata.combatInfo.defenderCardId;
    const defCard = (after.discardPiles[userId] ?? []).find((c) => c.id === defId);
    const basketEf = defCard?.effects?.find((e) => e.type === EffectType.ALLOW_BASKET_DEFENSE);
    if (defCard && basketEf) {
      pushUniqueEffect({
        effectId: basketEf.id,
        catalogId: defCard.cardId,
        cardName: defCard.nameEn ?? defCard.name,
        type: EffectType.ALLOW_BASKET_DEFENSE,
        timing: basketEf.timing,
        outcome: 'APPLIED',
        targets: [userId],
        note: 'Basket defense played',
      });
    }
  }

  //   - HOUDINI_DEFEAT_RECOVERY: Houdini/Bess saved from lethal combat damage (opens recovery PLACE pending)
  const beforePendingIdsForSpecial = new Set((before.metadata.pendingEffects ?? []).map((p) => p.id));
  for (const p of after.metadata.pendingEffects ?? []) {
    if (beforePendingIdsForSpecial.has(p.id)) continue;
    const meta = lookupEffectMeta(p.id);
    if (meta?.effect.type === EffectType.HOUDINI_DEFEAT_RECOVERY) {
      pushUniqueEffect({
        effectId: meta.effect.id,
        catalogId: meta.card.cardId,
        cardName: meta.card.nameEn ?? meta.card.name,
        type: EffectType.HOUDINI_DEFEAT_RECOVERY,
        timing: meta.effect.timing,
        outcome: 'APPLIED',
        value: meta.effect.value ?? 4,
        targets: p.fighterIds ?? [p.playerId],
        note: 'Houdini defeat recovery triggered',
      });
    }
  }

  //   - HOUDINI_HAND_SHIELD: Houdini reveals 'A Magician Never Reveals His Secrets' to cancel hand look
  if (action === 'resolvePendingEffect') {
    const afterPendingIdSet = new Set((after.metadata.pendingEffects ?? []).map((p) => p.id));
    for (const bp of before.metadata.pendingEffects ?? []) {
      if (bp.cardChoice === 'REVEAL_HAND_SHIELD' && !afterPendingIdSet.has(bp.id)) {
        const shieldCard = bp.revealedCards?.[0];
        const shieldEf = shieldCard?.effects?.find((e) => e.type === EffectType.HOUDINI_HAND_SHIELD);
        if (shieldCard && shieldEf) {
          pushUniqueEffect({
            effectId: shieldEf.id,
            catalogId: shieldCard.cardId,
            cardName: shieldCard.nameEn ?? shieldCard.name,
            type: EffectType.HOUDINI_HAND_SHIELD,
            timing: shieldEf.timing,
            outcome: 'APPLIED',
            targets: [bp.playerId],
            note: 'Hand shield revealed and cancelled hand inspection',
          });
        }
      }
    }
  }

  const enrichedEffects: QaMechanicEffectRecord[] = effects.map((e) => {
    if (e.whenKind) return e;
    const wk = lookupEffectMeta(e.effectId)?.effect.when?.kind;
    return wk ? { ...e, whenKind: wk } : e;
  });

  // 3) State deltas
  const hpDeltas: Record<string, number> = {};
  const movedFighters: string[] = [];
  const beforeFighters = new Map(before.fighters.map((f) => [f.id, f]));
  for (const f of after.fighters) {
    const bf = beforeFighters.get(f.id);
    if (!bf) continue;
    if (f.health !== bf.health) hpDeltas[f.id] = f.health - bf.health;
    if (f.position.x !== bf.position.x || f.position.y !== bf.position.y) movedFighters.push(f.id);
  }

  const handSizeAfter = Object.fromEntries(
    Object.entries(after.handZones).map(([uid, hz]) => [uid, hz.cards.length]),
  );
  const deckSizeAfter = Object.fromEntries(
    Object.entries(after.decks).map(([uid, dk]) => [uid, dk.drawPile.length]),
  );

  const stanceChanged: Record<string, string> = {};
  for (const [uid, st] of Object.entries(after.metadata.heroStances ?? {})) {
    if (before.metadata.heroStances?.[uid] !== st) stanceChanged[uid] = st;
  }

  const beforePendingIds = new Set((before.metadata.pendingEffects ?? []).map((p) => p.id));
  const afterPendingIds = new Set((after.metadata.pendingEffects ?? []).map((p) => p.id));
  const pendingOpened = (after.metadata.pendingEffects ?? [])
    .filter((p) => !beforePendingIds.has(p.id))
    .map((p) => `${p.type}:${p.cardChoice ?? p.id}`);
  const pendingResolved = (before.metadata.pendingEffects ?? [])
    .filter((p) => !afterPendingIds.has(p.id))
    .map((p) => `${p.type}:${p.cardChoice ?? p.id}`);

  let cancelledSide: QaMechanicTraceEntry['cancelledSide'];
  if (lc && lc.seq === after.sequenceNumber) {
    const ac = lc.attackerCardCancelled;
    const dc = lc.defenderCardCancelled;
    if (ac && dc) cancelledSide = 'BOTH';
    else if (ac) cancelledSide = 'ATTACKER';
    else if (dc) cancelledSide = 'DEFENDER';
  }

  const entry: QaMechanicTraceEntry = {
    seq: after.sequenceNumber,
    turn: after.turnCount,
    action,
    playerId: userId,
    cardsPlayed,
    effects: enrichedEffects,
    hpDeltas,
    movedFighters,
    handSizeAfter,
    deckSizeAfter,
    ...(Object.keys(stanceChanged).length > 0 ? { stanceChanged } : {}),
    pendingOpened,
    pendingResolved,
    ...(cancelledSide ? { cancelledSide } : {}),
  };

  const prevTrace = after.metadata.qaTrace ?? [];
  const nextTrace = [...prevTrace, entry].slice(-QA_TRACE_MAX_ENTRIES);

  const nextMeta = { ...after.metadata, qaTrace: nextTrace };
  delete (nextMeta as { qaStepEffects?: unknown }).qaStepEffects;

  return {
    ...after,
    metadata: nextMeta,
  };
}
