/**
 * Developer / QA Match Lab contracts for deterministic hand replenishment,
 * controlled state presets, and authoritative mechanic-verification telemetry.
 *
 * Strictly gated behind UNMATCHED_QA_MENU_ENABLED=1 (never active in production).
 */

export type QaRefillPolicy =
  | 'NORMAL'
  | 'CYCLE_ALL_UNIQUE'
  | 'ORDERED_DECK'
  | 'SCRIPTED_REFILL_QUEUE';

export interface QaPlayerHandConfig {
  readonly policy: QaRefillPolicy;
  /** Ordered list of catalog card IDs (Card.cardId) to deal & draw in sequence. */
  readonly refillQueue?: readonly string[];
  /** Current cursor index into refillQueue. */
  readonly cursor?: number;
  /** Wrap cursor back to 0 after exhausting refillQueue. */
  readonly loopQueue?: boolean;
  /** If target card is no longer in drawPile, pull/recycle a copy from discard/template. */
  readonly recycleFromDiscard?: boolean;
  /** Keep natural empty-deck exhaustion damage active (e.g., for DECK_EMPTY tests). */
  readonly allowExhaustion?: boolean;
  /** Optional automatic refill target hand size at turn start (when > 0). */
  readonly autoRefillToSize?: number;
  /** Tracked catalog IDs already dealt/drawn under CYCLE_ALL_UNIQUE. */
  readonly seenCatalogIds?: readonly string[];
}

export interface QaStatePreset {
  /** Place host and joiner heroes on adjacent passable cells immediately at match start. */
  readonly adjacentStart?: boolean;
  /** Place host and joiner heroes on adjacent cells belonging to DISJOINT zones (for NOT_SHARES_ZONE_WITH_OPPONENT). */
  readonly adjacentDifferentZones?: boolean;
  /** Place host at cell A, joiner at cell C (path A->B->C) where B shares no zone with A (for 1-maneuver LEFT_START_ZONE). */
  readonly distance2DifferentZone?: boolean;
  /** Place host and joiner heroes in the SAME zone but NOT adjacent (for NOT_ADJACENT_TO_OPPONENT). */
  readonly rangedSameZoneNonAdjacent?: boolean;
  /** Place two host fighters adjacent to joiner hero so OPPONENT_IS_FLANKED is true. */
  readonly flankJoiner?: boolean;
  /** Place a joiner sidekick adjacent to host hero (for WON_ATTACK_AGAINST_SIDEKICK). */
  readonly targetSidekickAdjacent?: boolean;
  /** Place a host sidekick adjacent to joiner hero (for sidekick-only cards like Shakespeare's Again). */
  readonly hostSidekickAdjacent?: boolean;
  /** Start Jekyll & Hyde host hero transformed as Mr. Hyde (for IS_ATTACKING Mr. Hyde tests). */
  readonly hostStartAsHyde?: boolean;
  /** Place a fog token on host hero's starting cell (for ON_FOG / STARTED_ON_FOG). */
  readonly fogOnHostStart?: boolean;
  readonly hostHp?: number;
  readonly joinerHp?: number;
  /** Raise both heroes' maxHealth & health to at least N so long full-deck sweeps finish cleanly. */
  readonly boostHeroHpTo?: number;
  readonly hostRage?: number;
  readonly hostDrawPileSize?: number;
  readonly hostStartingHandSize?: number;
  readonly joinerStartingHandSize?: number;
}

export interface QaMatchConfig {
  readonly enabled: boolean;
  readonly recordTrace?: boolean;
  readonly scenarioId?: string;
  readonly preset?: QaStatePreset;
  /** Pre-start seat-keyed hand configs (resolved to userIds on initializeGameState). */
  readonly host?: QaPlayerHandConfig;
  readonly joiner?: QaPlayerHandConfig;
  /** Runtime userId-keyed hand configs. */
  readonly players?: Readonly<Record<string, QaPlayerHandConfig>>;
  /** Monotonic counter for synthetic QA recycled instance IDs. */
  readonly recycleSeq?: number;
}

export interface QaPlayedCardRecord {
  readonly instanceId: string;
  readonly catalogId: string;
  readonly name: string;
  readonly cardType: string;
  readonly role: 'ATTACK' | 'DEFENSE' | 'SCHEME' | 'BOOST' | 'DISCARD' | 'OTHER';
}

export interface QaMechanicEffectRecord {
  readonly effectId: string;
  readonly catalogId: string;
  readonly cardName: string;
  readonly type: string;
  readonly timing: string;
  readonly whenKind?: string;
  readonly outcome: 'APPLIED' | 'CHOICE' | 'NO_TARGETS' | 'MANUAL' | 'FAILED';
  readonly value?: number;
  readonly targets: readonly string[];
  readonly note?: string;
}

export interface QaMechanicTraceEntry {
  readonly seq: number;
  readonly turn: number;
  readonly action: string;
  readonly playerId: string;
  readonly cardsPlayed: readonly QaPlayedCardRecord[];
  readonly effects: readonly QaMechanicEffectRecord[];
  readonly hpDeltas: Readonly<Record<string, number>>;
  readonly movedFighters: readonly string[];
  readonly handSizeAfter: Readonly<Record<string, number>>;
  readonly deckSizeAfter: Readonly<Record<string, number>>;
  readonly stanceChanged?: Readonly<Record<string, string>>;
  readonly pendingOpened: readonly string[];
  readonly pendingResolved: readonly string[];
  readonly cancelledSide?: 'ATTACKER' | 'DEFENDER' | 'BOTH';
}

export const QA_TRACE_MAX_ENTRIES = 160;

export function isQaMenuEnabled(): boolean {
  const flag = (process.env.UNMATCHED_QA_MENU_ENABLED ?? '').trim().toLowerCase();
  return flag === '1' || flag === 'true' || flag === 'yes';
}
