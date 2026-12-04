/**
 * Board Special Mechanics — unified server-side rules for all 6 Unmatched board
 * mechanics groups across all 29 official boards:
 *
 *  1. Secret Passages (`baskerville-manor`, `soho`, `king-solomons-mine`):
 *     - Keyhole spaces are reachable for 1 movement as if connected.
 *     - Large fighters CANNOT use secret passages.
 *     - Secret passage links are NOT adjacent for melee attacks, ranged/zone rules,
 *       or "adjacent fighter" card effects.
 *  2. Heorot Doors (`heorot`):
 *     - 4 hall doorways, 3 portable door tokens starting OPEN (`startClosed: 0`).
 *     - Closing an open doorway costs 0 movement (takes token from pool, or relocates
 *       an existing closed door token when pool is empty).
 *     - Opening a closed doorway costs 1 movement point (returns token to pool).
 *     - While CLOSED, a doorway blocks movement, adjacency, melee/ranged attacks,
 *       and zone line-of-sight across its `doorEdges`.
 *  3. Directional & Special Transitions:
 *     - `hanging-gardens` (High Ground): +1 attack bonus along `highGroundArrows`
 *       (`from -> to`), adjacent attacks only, uncancellable by Feint, bidirectional move.
 *     - `raptor-paddock`, `kaer-morhen`, `santas-workshop` (One-Way Drops): movement
 *       ONLY in arrow direction (`from -> to`), adjacency & combat bidirectional;
 *       Large fighters ignore one-way drop restrictions.
 *     - `naglfar` (Deck Connectors): 4 colored vertical deck links, bidirectional &
 *       adjacent for all purposes.
 *     - `santas-workshop` (Conveyor Belt): 6 conveyor spaces shifting non-Large fighters
 *       simultaneously 1 step along the track toward an empty yellow gift-bin space at
 *       end of turn (Large fighters immune).
 *  4. Marvel Battlefield Item Tokens (`hells-kitchen`, `helicarrier`, `navy-pier`,
 *     `sanctum-sanctorum`, `the-raft`):
 *     - 6 designated item slots (combat / scheme), pickup & one-time activation + discard.
 *  5. Large Fighter 2-Space Occupancy (`t-rex-paddock` + general Large rules):
 *     - 2 connected spaces (`position` + `secondaryPosition`), adjacency/zones/reach-2
 *       from either space, blocks both spaces, no secret passages, immune to conveyor
 *       and one-way drop restrictions.
 *  6. Tales to Amaze Co-op Boards (`mcminnville-or`, `point-pleasant`):
 *     - `mcminnville-or`: 8 numbered Alien Fields (1-8), alien placement/removal & UFO
 *       threat track progression.
 *     - `point-pleasant`: 4 numbered Mothman Bridges (1-4), Doom tokens, threat track,
 *       single discard removing BOOST Doom AND optionally activating bridge effect,
 *       bridge destruction in order 1->2->3->4 at Doom/threat threshold.
 *
 * Pure module (zero Nest DI): safe to import from board-topology, movement, combat,
 * turn lifecycle, initialization, and serialization without circular dependencies.
 */

import type { BoardState, Cell } from '../game-engine/models/board.model';
import { getCellZones } from '../game-engine/models/board.model';
import { FighterType, type Fighter, type Position } from '../game-engine/models/fighter.model';
import type { GameState } from '../game-engine/models/game-state.model';
import { isTrick } from '../game-engine/engine/loki';

// ============================================================================
// Canonical Mechanics Config Schema (matches *.topology.json `mechanics` 1:1)
// ============================================================================

export type TrayPreset = 'T2' | 'T2-LG';
export type BoardSizeClass = 'std' | 'compact' | 'lg';

export interface BoardSizeInfo {
  readonly widthPx: number;
  readonly heightPx: number;
  readonly sizeClass: BoardSizeClass;
}

export interface SecretPassagesConfig {
  readonly spaces: readonly string[];
  readonly moveCost: number;
  readonly countsAsAdjacent: boolean;
  readonly largeFightersAllowed: boolean;
}

export interface DoorwayConfig {
  readonly id: string;
  readonly label: string;
  readonly labelRu?: string;
  readonly anchorPx?: { readonly x: number; readonly y: number };
  readonly thresholdSegmentPx?: readonly [readonly [number, number], readonly [number, number]];
  readonly edges: readonly (readonly [string, string])[];
}

export interface DoorsConfig {
  readonly tokens: number;
  readonly hallEntrances: number;
  readonly startClosed: number;
  readonly doorways: readonly DoorwayConfig[];
  readonly doorEdges: readonly (readonly [string, string])[];
}

export interface HighGroundArrow {
  readonly from: string;
  readonly to: string;
  readonly bonus: number;
}

export interface HighGroundRules {
  readonly attackBonus: number;
  readonly adjacentOnly: boolean;
  readonly movementBidirectional: boolean;
  readonly cancelableByFeint: boolean;
}

export interface OneWayEdge {
  readonly from: string;
  readonly to: string;
  readonly label?: string;
}

export interface OneWayRules {
  readonly restrictsMovementOnly: boolean;
  readonly countsAsAdjacent: boolean;
  readonly largeFightersIgnore: boolean;
}

export interface DeckConnectorConfig {
  readonly id: string;
  readonly symbol: string;
  readonly colorName: string;
  readonly colorHex: string;
  readonly upperSpace: string;
  readonly lowerSpace: string;
  readonly edge: readonly [string, string];
  readonly adjacentForAllPurposes: boolean;
  readonly upperAnchorPx?: { readonly x: number; readonly y: number };
  readonly lowerAnchorPx?: { readonly x: number; readonly y: number };
}

export interface ConveyorStepConfig {
  readonly index: number;
  readonly spaceId: string;
  readonly next: string;
  readonly direction: string;
}

export interface ConveyorRules {
  readonly catapultSpace: string;
  readonly launchZone: string;
  readonly trigger: string;
  readonly shiftSteps: number;
  readonly simultaneous: boolean;
  readonly largeFightersAffected: boolean;
}

export interface ItemTokenConfig {
  readonly slotIndex: number;
  readonly space: string;
  readonly kind: 'combat' | 'scheme';
  readonly icon?: string;
  readonly color?: string;
  readonly anchor?: { readonly x: number; readonly y: number };
}

export interface LargeFighterSupportConfig {
  readonly spacesOccupied: number;
  readonly meleeReachSpaces: number;
  readonly ignoresOneWayPaths: boolean;
  readonly cannotUseSecretPassages: boolean;
}

export interface AlienFieldConfig {
  readonly id: number;
  readonly label: string;
  readonly region: string;
  readonly perimeterSpaces: readonly string[];
  readonly centerPx: readonly [number, number];
  readonly maxAliens: number;
}

export type BridgeTokenType =
  | 'Covered Bridge'
  | 'Drawbridge'
  | 'Suspension Bridge'
  | 'Truss Bridge';

export interface MothmanBridgeConfig {
  readonly id: number;
  readonly label: string;
  readonly location: string;
  readonly between: readonly [string, string];
  readonly anchorPx: readonly [number, number];
  readonly maxDoom: number;
}

export interface BridgeRulesConfig {
  readonly destroyOrder: readonly number[];
  readonly maxDoomTokensPerBridge: number;
  readonly actsAsConnectionWhenIntact: boolean;
  readonly bridgeTokenTypes: readonly BridgeTokenType[];
}

export interface CoopConfig {
  readonly villainStart: number;
  readonly villainStartSpace: string;
  readonly heroStarts: readonly number[];
  readonly playableCompetitive: boolean;
  readonly threatTrackMax: number;
}

export interface BoardMechanicsConfig {
  readonly trayPreset: TrayPreset;
  readonly boardSize: BoardSizeInfo;
  readonly isCoop: boolean;
  readonly secretPassages?: SecretPassagesConfig;
  readonly doors?: DoorsConfig;
  readonly highGroundArrows?: readonly HighGroundArrow[];
  readonly highGroundRules?: HighGroundRules;
  readonly oneWayEdges?: readonly OneWayEdge[];
  readonly oneWayRules?: OneWayRules;
  readonly deckConnectors?: readonly DeckConnectorConfig[];
  readonly conveyorTrack?: readonly ConveyorStepConfig[];
  readonly conveyorRules?: ConveyorRules;
  readonly itemTokens?: readonly ItemTokenConfig[];
  readonly largeFighterSupport?: LargeFighterSupportConfig;
  readonly alienFields?: readonly AlienFieldConfig[];
  readonly bridges?: readonly MothmanBridgeConfig[];
  readonly bridgeRules?: BridgeRulesConfig;
  readonly coopConfig?: CoopConfig;
}

// ============================================================================
// Runtime Mechanics State (stored on BoardState.mechanicsState)
// ============================================================================

export interface DoorsRuntimeState {
  /** doorwayId -> true when CLOSED (door token placed), false when OPEN */
  readonly closedDoorways: Readonly<Record<string, boolean>>;
  /** Portable door tokens currently available in the pool (Heorot starts with 3) */
  readonly tokensInPool: number;
}

export type ItemTokenEffectKind =
  | 'COMBAT_BONUS'
  | 'SCHEME_DAMAGE'
  | 'SCHEME_HEAL'
  | 'SCHEME_DRAW'
  | 'SCHEME_MOVE';

export interface ItemTokenSlotState {
  readonly slotIndex: number;
  readonly tokenId: string;
  readonly spaceId: string;
  readonly kind: 'combat' | 'scheme';
  readonly name: string;
  readonly value: number;
  readonly effectKind: ItemTokenEffectKind;
  readonly available: boolean;
  readonly pickedUpByFighterId?: string;
  readonly pickedUpByPlayerId?: string;
  readonly consumed?: boolean;
}

export interface AlienFieldState {
  readonly id: number;
  readonly aliens: number;
  readonly completed: boolean;
}

export interface MothmanBridgeState {
  readonly id: number;
  readonly tokenType: BridgeTokenType;
  readonly doom: number;
  readonly destroyed: boolean;
  readonly effectActivatedThisRound?: boolean;
}

export interface CoopThreatState {
  readonly threat: number;
  readonly threatMax: number;
  readonly threatTriggers: number;
  readonly round: number;
  readonly active: boolean;
  readonly coopLoss?: boolean;
}

export interface BoardMechanicsRuntimeState {
  readonly doors?: DoorsRuntimeState;
  readonly itemTokens?: readonly ItemTokenSlotState[];
  readonly alienFields?: readonly AlienFieldState[];
  readonly bridges?: readonly MothmanBridgeState[];
  readonly coop?: CoopThreatState;
}

export interface BoardMechanicMutationResult {
  readonly success: boolean;
  readonly state: GameState;
  readonly error?: string;
  readonly code?: string;
}

/** Minimal board slice that mechanics read */
export type MechanicsBoard = Pick<BoardState, 'width' | 'height' | 'cells'> &
  Partial<Pick<BoardState, 'doors' | 'tokens' | 'mechanics' | 'mechanicsState'>>;

// ============================================================================
// Low-level Geometry / Space Lookup Helpers
// ============================================================================

function cellKeyStr(p: Position): string {
  return `${p.x}:${p.y}`;
}

function samePosition(a: Position, b: Position): boolean {
  return a.x === b.x && a.y === b.y;
}

function living(f: Fighter): boolean {
  return f.health > 0 && !f.isDefeated && f.position.x >= 0 && f.position.y >= 0;
}

/** Canonical undirected space-pair key (`A|B` sorted). */
export function canonicalEdgeKey(spaceA: string, spaceB: string): string {
  return spaceA < spaceB ? `${spaceA}|${spaceB}` : `${spaceB}|${spaceA}`;
}

/** Read spaceId of a board coordinate (undefined on grid boards or obstacles). */
export function getSpaceIdAt(
  board: MechanicsBoard | null | undefined,
  pos: Position,
): string | undefined {
  if (!board?.cells) return undefined;
  return board.cells[pos.y]?.[pos.x]?.spaceId;
}

/** Find board coordinate for a spaceId. */
export function findPositionBySpaceId(
  board: MechanicsBoard | null | undefined,
  spaceId: string,
): Position | undefined {
  if (!board?.cells || !spaceId) return undefined;
  for (let y = 0; y < board.cells.length; y++) {
    const row = board.cells[y];
    if (!Array.isArray(row)) continue;
    for (let x = 0; x < row.length; x++) {
      if (row[x]?.spaceId === spaceId) {
        return { x, y };
      }
    }
  }
  return undefined;
}

function isCellPassableTerrain(cell: Cell | undefined): boolean {
  if (!cell) return false;
  return !(cell.type === 'wall' || cell.type === 'obstacle' || (cell.type === 'door' && !cell.isOpen));
}

function resolveSpaceId(
  board: MechanicsBoard | null | undefined,
  posOrId: Position | string,
): string | undefined {
  return typeof posOrId === 'string' ? posOrId : getSpaceIdAt(board, posOrId);
}

// ============================================================================
// Mechanics Config Detection & Runtime State Initialization
// ============================================================================

/** True if the board carries any active gameplay special mechanics beyond standard layout. */
export function hasActiveBoardMechanics(config: BoardMechanicsConfig | null | undefined): boolean {
  if (!config) return false;
  return Boolean(
    config.secretPassages?.spaces?.length ||
      config.doors?.doorways?.length ||
      config.highGroundArrows?.length ||
      config.oneWayEdges?.length ||
      config.deckConnectors?.length ||
      config.conveyorTrack?.length ||
      config.itemTokens?.length ||
      config.largeFighterSupport ||
      config.alienFields?.length ||
      config.bridges?.length ||
      config.isCoop,
  );
}

const DEFAULT_SCHEME_TEMPLATES: readonly {
  readonly name: string;
  readonly effectKind: Exclude<ItemTokenEffectKind, 'COMBAT_BONUS'>;
  readonly value: number;
}[] = [
  { name: 'Battlefield Surge (Deal 1 Damage)', effectKind: 'SCHEME_DAMAGE', value: 1 },
  { name: 'Field Medkit (Heal 2)', effectKind: 'SCHEME_HEAL', value: 2 },
  { name: 'Tactical Intel (Draw 1)', effectKind: 'SCHEME_DRAW', value: 1 },
  { name: 'Adrenaline Boost (+2 Move)', effectKind: 'SCHEME_MOVE', value: 2 },
];

const DEFAULT_BRIDGE_TYPES: readonly BridgeTokenType[] = [
  'Covered Bridge',
  'Drawbridge',
  'Suspension Bridge',
  'Truss Bridge',
];

/**
 * Create the deterministic initial runtime state for a board's special mechanics.
 * Returns undefined when no runtime state is required.
 */
export function initBoardMechanicsRuntimeState(
  config: BoardMechanicsConfig | null | undefined,
  options: { readonly coopActive?: boolean } = {},
): BoardMechanicsRuntimeState | undefined {
  if (!config) return undefined;

  let hasRuntime = false;
  let doors: DoorsRuntimeState | undefined;
  let itemTokens: ItemTokenSlotState[] | undefined;
  let alienFields: AlienFieldState[] | undefined;
  let bridges: MothmanBridgeState[] | undefined;
  let coop: CoopThreatState | undefined;

  if (config.doors?.doorways?.length) {
    hasRuntime = true;
    const closedDoorways: Record<string, boolean> = {};
    for (const dw of config.doors.doorways) {
      closedDoorways[dw.id] = false;
    }
    const startClosed = Math.max(0, Math.min(config.doors.tokens, config.doors.startClosed ?? 0));
    for (let i = 0; i < startClosed && i < config.doors.doorways.length; i++) {
      closedDoorways[config.doors.doorways[i].id] = true;
    }
    doors = {
      closedDoorways,
      tokensInPool: Math.max(0, config.doors.tokens - startClosed),
    };
  }

  if (config.itemTokens?.length) {
    hasRuntime = true;
    let schemeIdx = 0;
    let combatIdx = 0;
    itemTokens = config.itemTokens.map((slot, idx) => {
      const slotIndex = Number.isInteger(slot.slotIndex) ? slot.slotIndex : idx;
      if (slot.kind === 'combat') {
        combatIdx++;
        return {
          slotIndex,
          tokenId: `item-combat-${slotIndex}`,
          spaceId: slot.space,
          kind: 'combat',
          name: `Battlefield Combat Item #${combatIdx} (+2)`,
          value: 2,
          effectKind: 'COMBAT_BONUS',
          available: true,
        };
      }
      const tmpl = DEFAULT_SCHEME_TEMPLATES[schemeIdx % DEFAULT_SCHEME_TEMPLATES.length];
      schemeIdx++;
      return {
        slotIndex,
        tokenId: `item-scheme-${slotIndex}`,
        spaceId: slot.space,
        kind: 'scheme',
        name: tmpl.name,
        value: tmpl.value,
        effectKind: tmpl.effectKind,
        available: true,
      };
    });
  }

  if (config.alienFields?.length) {
    hasRuntime = true;
    alienFields = config.alienFields.map((field) => ({
      id: field.id,
      aliens: 0,
      completed: false,
    }));
  }

  if (config.bridges?.length) {
    hasRuntime = true;
    const types = config.bridgeRules?.bridgeTokenTypes?.length
      ? config.bridgeRules.bridgeTokenTypes
      : DEFAULT_BRIDGE_TYPES;
    bridges = config.bridges.map((bridge, idx) => ({
      id: bridge.id,
      tokenType: types[idx % types.length],
      doom: 0,
      destroyed: false,
      effectActivatedThisRound: false,
    }));
  }

  if (config.isCoop || config.coopConfig || alienFields || bridges) {
    hasRuntime = true;
    coop = {
      threat: 0,
      threatMax: config.coopConfig?.threatTrackMax ?? 12,
      threatTriggers: 0,
      round: 1,
      active: options.coopActive ?? Boolean(config.isCoop),
    };
  }

  if (!hasRuntime) return undefined;
  return {
    ...(doors ? { doors } : {}),
    ...(itemTokens ? { itemTokens } : {}),
    ...(alienFields ? { alienFields } : {}),
    ...(bridges ? { bridges } : {}),
    ...(coop ? { coop } : {}),
  };
}

/** Build `boardState.doors` mirror (`doorwayId -> isOpen`) for Heorot boards. */
export function buildBoardDoorOpenMap(
  runtime: BoardMechanicsRuntimeState | undefined,
): Record<string, boolean> {
  const out: Record<string, boolean> = {};
  const closed = runtime?.doors?.closedDoorways;
  if (!closed) return out;
  for (const [id, isClosed] of Object.entries(closed)) {
    out[id] = !isClosed;
  }
  return out;
}

/** Build `boardState.tokens` mirror (`x:y -> item token summary`) for Marvel maps. */
export function buildBoardItemTokenMap(
  board: MechanicsBoard,
  runtime: BoardMechanicsRuntimeState | undefined,
): Record<string, unknown> {
  const out: Record<string, unknown> = {};
  for (const tok of runtime?.itemTokens ?? []) {
    if (!tok.available) continue;
    const pos = findPositionBySpaceId(board, tok.spaceId);
    if (!pos) continue;
    out[cellKeyStr(pos)] = {
      kind: 'item-token',
      tokenId: tok.tokenId,
      slotIndex: tok.slotIndex,
      spaceId: tok.spaceId,
      itemKind: tok.kind,
      name: tok.name,
      value: tok.value,
      effectKind: tok.effectKind,
      available: true,
    };
  }
  return out;
}

// ============================================================================
// GROUP 5: Large Fighter 2-Space Occupancy Helpers (used across Groups 1, 3, 5, 6)
// ============================================================================

/** Large fighters (T. Rex, FighterType.HUGE, or explicit isLarge: true). */
export function isLargeFighter(fighter: Fighter | null | undefined): boolean {
  if (!fighter) return false;
  return (
    fighter.isLarge === true ||
    fighter.type === FighterType.HUGE ||
    fighter.heroSlug === 't-rex'
  );
}

/** All board coordinates occupied by a fighter (2 for a Large fighter with secondaryPosition, else 1). */
export function getFighterOccupiedPositions(fighter: Fighter): readonly Position[] {
  if (
    isLargeFighter(fighter) &&
    fighter.secondaryPosition &&
    Number.isInteger(fighter.secondaryPosition.x) &&
    Number.isInteger(fighter.secondaryPosition.y) &&
    fighter.secondaryPosition.x >= 0 &&
    fighter.secondaryPosition.y >= 0 &&
    !samePosition(fighter.position, fighter.secondaryPosition)
  ) {
    return [fighter.position, fighter.secondaryPosition];
  }
  return [fighter.position];
}

/** True if `fighter` occupies `pos` with either its primary or secondary space. */
export function isFighterOccupyingPosition(fighter: Fighter, pos: Position): boolean {
  return getFighterOccupiedPositions(fighter).some((p) => samePosition(p, pos));
}

/** All spaceIds occupied by a fighter on a topology board. */
export function getFighterSpaceIds(
  board: MechanicsBoard | null | undefined,
  fighter: Fighter,
): string[] {
  const out: string[] = [];
  for (const pos of getFighterOccupiedPositions(fighter)) {
    const sid = getSpaceIdAt(board, pos);
    if (sid && !out.includes(sid)) out.push(sid);
  }
  return out;
}

/** Set of `x:y` keys occupied by all living fighters (optionally excluding one fighter id). */
export function getOccupiedPositionKeys(
  fighters: readonly Fighter[],
  excludeFighterId?: string,
): Set<string> {
  const keys = new Set<string>();
  for (const f of fighters) {
    if (f.id === excludeFighterId || !living(f)) continue;
    for (const pos of getFighterOccupiedPositions(f)) {
      keys.add(cellKeyStr(pos));
    }
  }
  return keys;
}

/** True if a Large fighter can legally occupy the pair `(primary, secondary)` on `state`. */
export function canLargeFighterOccupyPair(
  state: Pick<GameState, 'boardState' | 'fighters'>,
  fighterId: string,
  primary: Position,
  secondary: Position,
  adjacentFn: (board: MechanicsBoard, a: Position, b: Position) => boolean,
): boolean {
  if (samePosition(primary, secondary)) return false;
  const board = state.boardState;
  const c1 = board.cells[primary.y]?.[primary.x];
  const c2 = board.cells[secondary.y]?.[secondary.x];
  if (!isCellPassableTerrain(c1) || !isCellPassableTerrain(c2)) return false;
  if (!adjacentFn(board, primary, secondary)) return false;
  const occupied = getOccupiedPositionKeys(state.fighters, fighterId);
  return !occupied.has(cellKeyStr(primary)) && !occupied.has(cellKeyStr(secondary));
}

/**
 * Determine the Large fighter's `secondaryPosition` after moving along `path`
 * from `prevPrimary` to `dest`. Prefers the immediately preceding space of the
 * movement path (natural trailing footprint) if free and adjacent; otherwise
 * falls back to any free adjacent passable space.
 */
export function resolveLargeFighterSecondaryAfterMove(
  state: Pick<GameState, 'boardState' | 'fighters'>,
  fighterId: string,
  prevPrimary: Position,
  dest: Position,
  path: readonly Position[],
  neighboursFn: (board: MechanicsBoard, pos: Position) => readonly Position[],
  adjacentFn: (board: MechanicsBoard, a: Position, b: Position) => boolean,
): Position | undefined {
  const occupied = getOccupiedPositionKeys(state.fighters, fighterId);
  const candidates: Position[] = [];
  if (path.length >= 2) {
    candidates.push(path[path.length - 2]);
  }
  candidates.push(prevPrimary);
  for (const nb of neighboursFn(state.boardState, dest)) {
    candidates.push(nb);
  }
  for (const cand of candidates) {
    if (samePosition(cand, dest)) continue;
    const cell = state.boardState.cells[cand.y]?.[cand.x];
    if (!isCellPassableTerrain(cell)) continue;
    if (!adjacentFn(state.boardState, dest, cand)) continue;
    if (occupied.has(cellKeyStr(cand))) continue;
    return { x: cand.x, y: cand.y };
  }
  return undefined;
}

/** True if any space occupied by `a` is adjacent to any space occupied by `b`. */
export function areFightersAdjacent(
  board: MechanicsBoard | null | undefined,
  a: Fighter,
  b: Fighter,
  adjacentFn: (board: MechanicsBoard | null | undefined, p1: Position, p2: Position) => boolean,
): boolean {
  for (const pa of getFighterOccupiedPositions(a)) {
    for (const pb of getFighterOccupiedPositions(b)) {
      if (adjacentFn(board, pa, pb)) return true;
    }
  }
  return false;
}

/** True if any space occupied by `fighter` is adjacent to `pos`. */
export function isFighterAdjacentToPosition(
  board: MechanicsBoard | null | undefined,
  fighter: Fighter,
  pos: Position,
  adjacentFn: (board: MechanicsBoard | null | undefined, p1: Position, p2: Position) => boolean,
): boolean {
  return getFighterOccupiedPositions(fighter).some((p) => adjacentFn(board, p, pos));
}

/** Minimum board graph distance between any space of `a` and any space of `b`. */
export function getFighterMinBoardDistance(
  board: MechanicsBoard | null | undefined,
  a: Fighter,
  b: Fighter,
  distanceFn: (board: MechanicsBoard | null | undefined, p1: Position, p2: Position) => number,
): number {
  let best = Infinity;
  for (const pa of getFighterOccupiedPositions(a)) {
    for (const pb of getFighterOccupiedPositions(b)) {
      const d = distanceFn(board, pa, pb);
      if (d < best) best = d;
    }
  }
  return best;
}

/** True if any space of `a` shares an unobstructed zone with any space of `b`. */
export function areFightersInSameZone(
  board: MechanicsBoard,
  a: Fighter,
  b: Fighter,
): boolean {
  for (const pa of getFighterOccupiedPositions(a)) {
    for (const pb of getFighterOccupiedPositions(b)) {
      if (hasZoneLineOfSight(board, pa, pb)) return true;
    }
  }
  return false;
}

/**
 * Large fighter melee reach check: Large fighters can make melee attacks at
 * distance <= `meleeReachSpaces` (default 2) from EITHER occupied space,
 * including over intervening fighters.
 */
export function canLargeFighterAttackAtRange(
  board: MechanicsBoard | null | undefined,
  attacker: Fighter,
  target: Fighter,
  distanceFn: (board: MechanicsBoard | null | undefined, p1: Position, p2: Position) => number,
): boolean {
  if (!isLargeFighter(attacker)) return false;
  const maxReach = board?.mechanics?.largeFighterSupport?.meleeReachSpaces ?? 2;
  const dist = getFighterMinBoardDistance(board, attacker, target, distanceFn);
  return dist >= 1 && dist <= maxReach;
}

// ============================================================================
// GROUP 1: Secret Passages (`baskerville-manor`, `soho`, `king-solomons-mine`)
// ============================================================================

/** True if `posOrId` is a keyhole / secret passage space on `board`. */
export function isSecretPassageSpace(
  board: MechanicsBoard | null | undefined,
  posOrId: Position | string,
): boolean {
  const spaces = board?.mechanics?.secretPassages?.spaces;
  if (!spaces?.length) return false;
  const sid = resolveSpaceId(board, posOrId);
  return Boolean(sid && spaces.includes(sid));
}

/**
 * True if `fighter` may move from `from` directly to `to` via a Secret Passage
 * (costs 1 movement; Large fighters CANNOT use secret passages; spaces linked
 * only by secret passage are NOT adjacent for combat or card effects).
 */
export function canUseSecretPassage(
  board: MechanicsBoard | null | undefined,
  from: Position | string,
  to: Position | string,
  fighter?: Fighter,
): boolean {
  const cfg = board?.mechanics?.secretPassages;
  if (!cfg?.spaces?.length) return false;
  if (!cfg.largeFightersAllowed && isLargeFighter(fighter)) return false;
  const fromId = resolveSpaceId(board, from);
  const toId = resolveSpaceId(board, to);
  if (!fromId || !toId || fromId === toId) return false;
  return cfg.spaces.includes(fromId) && cfg.spaces.includes(toId);
}

/**
 * All destination positions reachable in 1 movement point from `from` via Secret Passages.
 * Empty for Large fighters or boards/spaces without secret passages.
 */
export function getSecretPassageTargets(
  board: MechanicsBoard | null | undefined,
  from: Position,
  fighter?: Fighter,
): Position[] {
  const cfg = board?.mechanics?.secretPassages;
  if (!cfg?.spaces?.length) return [];
  if (!cfg.largeFightersAllowed && isLargeFighter(fighter)) return [];
  const fromId = getSpaceIdAt(board, from);
  if (!fromId || !cfg.spaces.includes(fromId)) return [];
  const out: Position[] = [];
  for (const targetId of cfg.spaces) {
    if (targetId === fromId) continue;
    const pos = findPositionBySpaceId(board, targetId);
    if (pos) out.push(pos);
  }
  return out;
}

// ============================================================================
// GROUP 2: Heorot Doors (`heorot`)
// ============================================================================

/** Fast check: does `board` currently have ANY closed Heorot doorway? */
export function hasClosedDoors(board: MechanicsBoard | null | undefined): boolean {
  const closed = board?.mechanicsState?.doors?.closedDoorways;
  if (!closed) return false;
  for (const v of Object.values(closed)) {
    if (v === true) return true;
  }
  return false;
}

/** Find doorway definition by id. */
export function findDoorwayById(
  board: MechanicsBoard | null | undefined,
  doorwayId: string,
): DoorwayConfig | undefined {
  return board?.mechanics?.doors?.doorways?.find((d) => d.id === doorwayId);
}

/** Find the Heorot doorway whose threshold edges include `(a, b)`, if any. */
export function findDoorwayForEdge(
  board: MechanicsBoard | null | undefined,
  a: Position | string,
  b: Position | string,
): DoorwayConfig | undefined {
  const doorways = board?.mechanics?.doors?.doorways;
  if (!doorways?.length) return undefined;
  const idA = resolveSpaceId(board, a);
  const idB = resolveSpaceId(board, b);
  if (!idA || !idB) return undefined;
  const key = canonicalEdgeKey(idA, idB);
  return doorways.find((dw) =>
    dw.edges.some(([u, v]) => canonicalEdgeKey(u, v) === key),
  );
}

/** True if doorway `doorwayId` is currently CLOSED. */
export function isDoorwayClosed(
  board: MechanicsBoard | null | undefined,
  doorwayId: string,
): boolean {
  return board?.mechanicsState?.doors?.closedDoorways?.[doorwayId] === true;
}

/** True if the edge between `a` and `b` is currently severed by a CLOSED Heorot doorway. */
export function isEdgeBlockedByDoor(
  board: MechanicsBoard | null | undefined,
  a: Position | string,
  b: Position | string,
): boolean {
  if (!hasClosedDoors(board)) return false;
  const doorway = findDoorwayForEdge(board, a, b);
  return doorway ? isDoorwayClosed(board, doorway.id) : false;
}

/**
 * Zone & Line-of-Sight check respecting closed Heorot doors:
 *  - Standard boards or boards with all doors open: simple zone intersection.
 *  - When any Heorot doorway is CLOSED:
 *    1) Direct closed-door edge is blocked immediately.
 *    2) Two spaces share unobstructed zone LoS iff there exists a shared zone `z`
 *       such that `b` is reachable from `a` via open edges whose spaces all belong to `z`.
 */
export function hasZoneLineOfSight(
  board: MechanicsBoard | null | undefined,
  a: Position,
  b: Position,
): boolean {
  if (!board?.cells) return false;
  const cellA = board.cells[a.y]?.[a.x];
  const cellB = board.cells[b.y]?.[b.x];
  const zonesA = getCellZones(cellA);
  const zonesB = getCellZones(cellB);
  if (zonesA.length === 0 || zonesB.length === 0) return false;
  const sharedZones = zonesA.filter((z) => zonesB.includes(z));
  if (sharedZones.length === 0) return false;

  if (!hasClosedDoors(board)) return true;
  if (samePosition(a, b)) return true;
  if (isEdgeBlockedByDoor(board, a, b)) return false;

  // BFS inside each shared zone over open topology links
  const targetKey = cellKeyStr(b);
  for (const zone of sharedZones) {
    const visited = new Set<string>([cellKeyStr(a)]);
    const queue: Position[] = [a];
    for (let i = 0; i < queue.length; i++) {
      const cur = queue[i];
      const curCell = board.cells[cur.y]?.[cur.x];
      const links = curCell?.links ?? [];
      for (const next of links) {
        const nk = cellKeyStr(next);
        if (visited.has(nk)) continue;
        if (isEdgeBlockedByDoor(board, cur, next)) continue;
        const nextCell = board.cells[next.y]?.[next.x];
        if (!nextCell || !getCellZones(nextCell).includes(zone)) continue;
        if (nk === targetKey) return true;
        visited.add(nk);
        queue.push(next);
      }
    }
  }
  return false;
}

/** Doorways bordering any space occupied by `fighter`. */
export function getAdjacentDoorwaysForFighter(
  board: MechanicsBoard | null | undefined,
  fighter: Fighter,
): DoorwayConfig[] {
  const doorways = board?.mechanics?.doors?.doorways;
  if (!doorways?.length) return [];
  const fighterSpaces = new Set(getFighterSpaceIds(board, fighter));
  if (fighterSpaces.size === 0) return [];
  return doorways.filter((dw) =>
    dw.edges.some(([u, v]) => fighterSpaces.has(u) || fighterSpaces.has(v)),
  );
}

/**
 * Close an OPEN Heorot doorway (0 movement cost).
 *  - Takes 1 token from `tokensInPool` when available.
 *  - When `tokensInPool === 0`, relocates an existing closed door token from
 *    `options.relocateFromDoorwayId` (opening the old doorway and closing the new one).
 */
export function closeHeorotDoor(
  state: GameState,
  doorwayId: string,
  options: { readonly fighterId?: string; readonly relocateFromDoorwayId?: string } = {},
): BoardMechanicMutationResult {
  const cfg = state.boardState.mechanics?.doors;
  if (!cfg) {
    return { success: false, state, error: 'Board has no Heorot doors', code: 'NO_BOARD_DOORS' };
  }
  const doorway = findDoorwayById(state.boardState, doorwayId);
  if (!doorway) {
    return { success: false, state, error: `Unknown doorway ${doorwayId}`, code: 'DOOR_NOT_FOUND' };
  }

  if (options.fighterId) {
    const fighter = state.fighters.find((f) => f.id === options.fighterId);
    if (!fighter || !living(fighter)) {
      return { success: false, state, error: 'Fighter is not alive on the board', code: 'FIGHTER_NOT_FOUND' };
    }
    const adj = getAdjacentDoorwaysForFighter(state.boardState, fighter);
    if (!adj.some((d) => d.id === doorwayId)) {
      return {
        success: false,
        state,
        error: `Fighter ${fighter.name} is not adjacent to doorway ${doorwayId}`,
        code: 'OUT_OF_RANGE',
      };
    }
  }

  const runtime =
    state.boardState.mechanicsState?.doors ??
    initBoardMechanicsRuntimeState(state.boardState.mechanics)?.doors!;

  if (runtime.closedDoorways[doorwayId]) {
    return {
      success: false,
      state,
      error: `Doorway ${doorwayId} is already closed`,
      code: 'DOOR_ALREADY_CLOSED',
    };
  }

  const nextClosed: Record<string, boolean> = { ...runtime.closedDoorways };
  let nextPool = runtime.tokensInPool;

  if (nextPool > 0) {
    nextClosed[doorwayId] = true;
    nextPool -= 1;
  } else {
    const fromId = options.relocateFromDoorwayId;
    if (!fromId || fromId === doorwayId || !nextClosed[fromId]) {
      return {
        success: false,
        state,
        error: 'Door token pool is empty; specify a closed doorway to relocate a door token from',
        code: 'DOOR_POOL_EMPTY',
      };
    }
    nextClosed[fromId] = false;
    nextClosed[doorwayId] = true;
  }

  const nextMechanicsState: BoardMechanicsRuntimeState = {
    ...(state.boardState.mechanicsState ?? {}),
    doors: {
      closedDoorways: nextClosed,
      tokensInPool: nextPool,
    },
  };

  const nextState: GameState = {
    ...state,
    boardState: {
      ...state.boardState,
      doors: {
        ...state.boardState.doors,
        ...buildBoardDoorOpenMap(nextMechanicsState),
      },
      mechanicsState: nextMechanicsState,
    },
  };
  return { success: true, state: nextState };
}

/**
 * Open a CLOSED Heorot doorway (costs 1 movement point; returns 1 token to pool).
 */
export function openHeorotDoor(
  state: GameState,
  doorwayId: string,
  options: { readonly fighterId?: string; readonly availableMovement?: number } = {},
): BoardMechanicMutationResult & { readonly movementCost: number } {
  const cfg = state.boardState.mechanics?.doors;
  if (!cfg) {
    return {
      success: false,
      state,
      movementCost: 0,
      error: 'Board has no Heorot doors',
      code: 'NO_BOARD_DOORS',
    };
  }
  const doorway = findDoorwayById(state.boardState, doorwayId);
  if (!doorway) {
    return {
      success: false,
      state,
      movementCost: 0,
      error: `Unknown doorway ${doorwayId}`,
      code: 'DOOR_NOT_FOUND',
    };
  }

  if (options.availableMovement !== undefined && options.availableMovement < 1) {
    return {
      success: false,
      state,
      movementCost: 1,
      error: 'Opening a closed Heorot door requires 1 movement point',
      code: 'NOT_ENOUGH_MOVEMENT',
    };
  }

  if (options.fighterId) {
    const fighter = state.fighters.find((f) => f.id === options.fighterId);
    if (!fighter || !living(fighter)) {
      return {
        success: false,
        state,
        movementCost: 0,
        error: 'Fighter is not alive on the board',
        code: 'FIGHTER_NOT_FOUND',
      };
    }
    const adj = getAdjacentDoorwaysForFighter(state.boardState, fighter);
    if (!adj.some((d) => d.id === doorwayId)) {
      return {
        success: false,
        state,
        movementCost: 0,
        error: `Fighter ${fighter.name} is not adjacent to doorway ${doorwayId}`,
        code: 'OUT_OF_RANGE',
      };
    }
  }

  const runtime =
    state.boardState.mechanicsState?.doors ??
    initBoardMechanicsRuntimeState(state.boardState.mechanics)?.doors!;

  if (!runtime.closedDoorways[doorwayId]) {
    return {
      success: false,
      state,
      movementCost: 0,
      error: `Doorway ${doorwayId} is already open`,
      code: 'DOOR_ALREADY_OPEN',
    };
  }

  const nextClosed: Record<string, boolean> = {
    ...runtime.closedDoorways,
    [doorwayId]: false,
  };
  const nextPool = Math.min(cfg.tokens, runtime.tokensInPool + 1);

  const nextMechanicsState: BoardMechanicsRuntimeState = {
    ...(state.boardState.mechanicsState ?? {}),
    doors: {
      closedDoorways: nextClosed,
      tokensInPool: nextPool,
    },
  };

  const nextState: GameState = {
    ...state,
    boardState: {
      ...state.boardState,
      doors: {
        ...state.boardState.doors,
        ...buildBoardDoorOpenMap(nextMechanicsState),
      },
      mechanicsState: nextMechanicsState,
    },
  };
  return { success: true, state: nextState, movementCost: 1 };
}

// ============================================================================
// GROUP 3: Directional & Special Transitions
// ============================================================================

/**
 * Hanging Gardens High Ground bonus:
 *  - +1 attack value when attacking an ADJACENT defender along a `highGroundArrows`
 *    direction (`from -> to`).
 *  - Adjacent attacks only; does NOT apply in reverse (`to -> from`) or at range >= 2.
 *  - Cannot be cancelled by Feint (applied as a board rule outside card cancellation).
 */
export function getHighGroundAttackBonusForPositions(
  board: MechanicsBoard | null | undefined,
  attackerPos: Position,
  defenderPos: Position,
): number {
  const arrows = board?.mechanics?.highGroundArrows;
  if (!arrows?.length) return 0;
  const fromId = getSpaceIdAt(board, attackerPos);
  const toId = getSpaceIdAt(board, defenderPos);
  if (!fromId || !toId || fromId === toId) return 0;
  const match = arrows.find((arrow) => arrow.from === fromId && arrow.to === toId);
  return match ? match.bonus : 0;
}

/** High Ground bonus checking all occupied spaces of attacker & defender (supports Large fighters). */
export function getHighGroundAttackBonus(
  board: MechanicsBoard | null | undefined,
  attacker: Fighter,
  defender: Fighter,
): number {
  const arrows = board?.mechanics?.highGroundArrows;
  if (!arrows?.length) return 0;
  let best = 0;
  for (const pa of getFighterOccupiedPositions(attacker)) {
    for (const pb of getFighterOccupiedPositions(defender)) {
      const bonus = getHighGroundAttackBonusForPositions(board, pa, pb);
      if (bonus > best) best = bonus;
    }
  }
  return best;
}

/** True if `fighter` ignores one-way drop restrictions on `board` (Large fighters). */
export function canIgnoreOneWayEdges(
  board: MechanicsBoard | null | undefined,
  fighter?: Fighter,
): boolean {
  if (!isLargeFighter(fighter)) return false;
  return board?.mechanics?.oneWayRules?.largeFightersIgnore !== false;
}

/**
 * True if moving from `from` to `to` is forbidden because `(to -> from)` is a
 * one-way drop edge and `(from -> to)` is not allowed for `fighter`.
 * NOTE: applies to MOVEMENT only — adjacency and combat remain bidirectional!
 */
export function isOneWayMoveBlocked(
  board: MechanicsBoard | null | undefined,
  from: Position | string,
  to: Position | string,
  fighter?: Fighter,
): boolean {
  const edges = board?.mechanics?.oneWayEdges;
  if (!edges?.length) return false;
  if (canIgnoreOneWayEdges(board, fighter)) return false;
  const fromId = resolveSpaceId(board, from);
  const toId = resolveSpaceId(board, to);
  if (!fromId || !toId || fromId === toId) return false;
  const hasReverseArrow = edges.some((e) => e.from === toId && e.to === fromId);
  if (!hasReverseArrow) return false;
  const hasForwardArrow = edges.some((e) => e.from === fromId && e.to === toId);
  return !hasForwardArrow;
}

/** Naglfar colored vertical deck connectors (bidirectional & adjacent for all purposes). */
export function getDeckConnectors(
  board: MechanicsBoard | null | undefined,
): readonly DeckConnectorConfig[] {
  return board?.mechanics?.deckConnectors ?? [];
}

/** Return the deck connector linking `a` and `b`, if any. */
export function getDeckConnectorBetween(
  board: MechanicsBoard | null | undefined,
  a: Position | string,
  b: Position | string,
): DeckConnectorConfig | undefined {
  const connectors = board?.mechanics?.deckConnectors;
  if (!connectors?.length) return undefined;
  const idA = resolveSpaceId(board, a);
  const idB = resolveSpaceId(board, b);
  if (!idA || !idB) return undefined;
  const key = canonicalEdgeKey(idA, idB);
  return connectors.find((c) => canonicalEdgeKey(c.upperSpace, c.lowerSpace) === key);
}

/** Santa's Workshop: true if `posOrId` is on the 6-space conveyor track. */
export function isConveyorSpace(
  board: MechanicsBoard | null | undefined,
  posOrId: Position | string,
): boolean {
  const track = board?.mechanics?.conveyorTrack;
  if (!track?.length) return false;
  const sid = resolveSpaceId(board, posOrId);
  return Boolean(sid && track.some((step) => step.spaceId === sid));
}

/** Find all empty passable spaces in a target zone (e.g. Santa's Workshop `"yellow"` Gift Bin), sorted by spaceId. */
export function findEmptyZoneSpaces(
  state: Pick<GameState, 'boardState' | 'fighters'>,
  zoneKey: string,
  excludeFighterId?: string,
): Position[] {
  const occupied = getOccupiedPositionKeys(state.fighters, excludeFighterId);
  const matches: Array<{ readonly pos: Position; readonly spaceId: string }> = [];
  for (let y = 0; y < state.boardState.cells.length; y++) {
    const row = state.boardState.cells[y];
    if (!Array.isArray(row)) continue;
    for (let x = 0; x < row.length; x++) {
      const cell = row[x];
      if (!isCellPassableTerrain(cell)) continue;
      if (!getCellZones(cell).includes(zoneKey)) continue;
      if (occupied.has(cellKeyStr({ x, y }))) continue;
      matches.push({ pos: { x, y }, spaceId: cell.spaceId ?? cellKeyStr({ x, y }) });
    }
  }
  matches.sort((a, b) => (a.spaceId < b.spaceId ? -1 : a.spaceId > b.spaceId ? 1 : 0));
  return matches.map((m) => m.pos);
}

export interface ConveyorShiftEntry {
  readonly fighterId: string;
  readonly from: Position;
  readonly to: Position;
  readonly catapulted: boolean;
}

/**
 * Compute where a single fighter on a conveyor space would shift (without mutating state).
 * Returns null if fighter is Large (immune), not on conveyor, immobilized, or blocked.
 */
export function computeConveyorDestination(
  state: Pick<GameState, 'boardState' | 'fighters'>,
  fighterId: string,
  preferredGiftBinSpaceId?: string,
): { readonly destination: Position; readonly catapulted: boolean } | null {
  const board = state.boardState;
  const track = board.mechanics?.conveyorTrack;
  if (!track?.length) return null;
  const fighter = state.fighters.find((f) => f.id === fighterId);
  if (!fighter || !living(fighter)) return null;
  if (isLargeFighter(fighter) && board.mechanics?.conveyorRules?.largeFightersAffected !== true) {
    return null;
  }
  if (fighter.effects.some((e) => e.type === 'immobilized')) return null;

  const sid = getSpaceIdAt(board, fighter.position);
  if (!sid) return null;
  const step = track.find((s) => s.spaceId === sid);
  if (!step) return null;

  const launchZone = board.mechanics?.conveyorRules?.launchZone ?? 'yellow';
  const catapultSpace = board.mechanics?.conveyorRules?.catapultSpace ?? track[track.length - 1].spaceId;

  if (step.spaceId === catapultSpace || !findPositionBySpaceId(board, step.next)) {
    const emptyBins = findEmptyZoneSpaces(state, launchZone, fighterId);
    if (emptyBins.length === 0) return null;
    if (preferredGiftBinSpaceId) {
      const prefPos = findPositionBySpaceId(board, preferredGiftBinSpaceId);
      if (prefPos && emptyBins.some((p) => samePosition(p, prefPos))) {
        return { destination: prefPos, catapulted: true };
      }
    }
    return { destination: emptyBins[0], catapulted: true };
  }

  const nextPos = findPositionBySpaceId(board, step.next);
  if (!nextPos) return null;
  const occupied = getOccupiedPositionKeys(state.fighters, fighterId);
  if (occupied.has(cellKeyStr(nextPos))) return null;
  return { destination: nextPos, catapulted: false };
}

/**
 * Santa's Workshop end-of-turn Conveyor Belt shift:
 * Simultaneously shifts all eligible (non-Large, non-immobilized) living fighters
 * on the 6 conveyor spaces 1 step along the conveyor chain toward the empty yellow
 * Gift Bin space. Evaluated front-to-back (`SW34 -> SW16`) so consecutive fighters
 * advance simultaneously without false self-blocking while immune/blocked fighters
 * still hold back anyone behind them.
 */
export function applyConveyorBeltShift(
  state: GameState,
  options: { readonly giftBinChoices?: Readonly<Record<string, string>> } = {},
): { readonly state: GameState; readonly moved: readonly ConveyorShiftEntry[] } {
  const board = state.boardState;
  const track = board.mechanics?.conveyorTrack;
  if (!track?.length) return { state, moved: [] };

  const ordered = [...track].sort((a, b) => b.index - a.index);
  let fighters = [...state.fighters];
  const moved: ConveyorShiftEntry[] = [];

  for (const step of ordered) {
    const pos = findPositionBySpaceId(board, step.spaceId);
    if (!pos) continue;
    const occupantIdx = fighters.findIndex(
      (f) => living(f) && isFighterOccupyingPosition(f, pos),
    );
    if (occupantIdx < 0) continue;
    const occupant = fighters[occupantIdx];
    const workState = { boardState: board, fighters };
    const result = computeConveyorDestination(
      workState,
      occupant.id,
      options.giftBinChoices?.[occupant.id],
    );
    if (!result) continue;
    const from = { x: occupant.position.x, y: occupant.position.y };
    const to = { x: result.destination.x, y: result.destination.y };
    fighters[occupantIdx] = { ...occupant, position: to };
    moved.push({ fighterId: occupant.id, from, to, catapulted: result.catapulted });
  }

  if (moved.length === 0) return { state, moved };
  return {
    state: {
      ...state,
      fighters,
    },
    moved,
  };
}

// ============================================================================
// GROUP 4: Marvel Battlefield Item Tokens
// ============================================================================

/** All item tokens currently still available on the board. */
export function getAvailableItemTokens(
  board: MechanicsBoard | null | undefined,
): readonly ItemTokenSlotState[] {
  return (board?.mechanicsState?.itemTokens ?? []).filter((t) => t.available && !t.consumed);
}

/** Find an available item token on `pos` (or undefined if none). */
export function getItemTokenAtPosition(
  board: MechanicsBoard | null | undefined,
  pos: Position,
): ItemTokenSlotState | undefined {
  const sid = getSpaceIdAt(board, pos);
  if (!sid) return undefined;
  return (board?.mechanicsState?.itemTokens ?? []).find(
    (t) => t.spaceId === sid && t.available && !t.consumed,
  );
}

/**
 * Pick up an available Battlefield Item token that `fighterId` is standing on.
 * Removes the token from the board space and assigns it to the fighter/player.
 */
export function pickupItemToken(
  state: GameState,
  fighterId: string,
  slotIndex?: number,
): BoardMechanicMutationResult & { readonly token?: ItemTokenSlotState } {
  const tokens = state.boardState.mechanicsState?.itemTokens;
  if (!tokens?.length) {
    return { success: false, state, error: 'Board has no item tokens', code: 'NO_ITEM_TOKENS' };
  }
  const fighter = state.fighters.find((f) => f.id === fighterId);
  if (!fighter || !living(fighter)) {
    return { success: false, state, error: 'Fighter not found or defeated', code: 'FIGHTER_NOT_FOUND' };
  }
  const fighterSpaces = new Set(getFighterSpaceIds(state.boardState, fighter));
  const target = tokens.find(
    (t) =>
      (slotIndex === undefined || t.slotIndex === slotIndex) &&
      fighterSpaces.has(t.spaceId),
  );
  if (!target) {
    return {
      success: false,
      state,
      error: 'Fighter is not standing on an item token space',
      code: 'FIGHTER_NOT_ON_TOKEN_SPACE',
    };
  }
  if (!target.available || target.consumed) {
    return {
      success: false,
      state,
      error: `Item token ${target.tokenId} is no longer available`,
      code: 'ITEM_TOKEN_UNAVAILABLE',
    };
  }

  const picked: ItemTokenSlotState = {
    ...target,
    available: false,
    pickedUpByFighterId: fighter.id,
    pickedUpByPlayerId: fighter.ownerId,
  };
  const nextTokens = tokens.map((t) => (t.slotIndex === target.slotIndex ? picked : t));
  const nextMechanicsState: BoardMechanicsRuntimeState = {
    ...(state.boardState.mechanicsState ?? {}),
    itemTokens: nextTokens,
  };
  const nextState: GameState = {
    ...state,
    boardState: {
      ...state.boardState,
      tokens: buildBoardItemTokenMap(state.boardState, nextMechanicsState),
      mechanicsState: nextMechanicsState,
    },
  };
  return { success: true, state: nextState, token: picked };
}

/**
 * Activate and discard a Marvel Battlefield Item token for its one-time combat or scheme bonus.
 * May activate either a token previously picked up by `playerId`/`fighterId` OR an available
 * token currently on `fighterId`'s space.
 */
export function activateItemToken(
  state: GameState,
  playerId: string,
  fighterId: string,
  tokenRef: string | number,
  options: { readonly targetFighterId?: string } = {},
): BoardMechanicMutationResult & {
  readonly token?: ItemTokenSlotState;
  readonly bonusApplied?: number;
  readonly effectApplied?: ItemTokenEffectKind;
} {
  const tokens = state.boardState.mechanicsState?.itemTokens;
  if (!tokens?.length) {
    return { success: false, state, error: 'Board has no item tokens', code: 'NO_ITEM_TOKENS' };
  }
  const fighter = state.fighters.find((f) => f.id === fighterId && f.ownerId === playerId);
  if (!fighter || !living(fighter)) {
    return { success: false, state, error: 'Fighter not found or not owned by player', code: 'FIGHTER_NOT_FOUND' };
  }

  const target = tokens.find((t) =>
    typeof tokenRef === 'number' ? t.slotIndex === tokenRef : t.tokenId === tokenRef,
  );
  if (!target) {
    return { success: false, state, error: `Item token ${String(tokenRef)} not found`, code: 'ITEM_TOKEN_NOT_FOUND' };
  }
  if (target.consumed) {
    return {
      success: false,
      state,
      error: `Item token ${target.tokenId} has already been used and discarded`,
      code: 'ITEM_TOKEN_ALREADY_CONSUMED',
    };
  }

  const fighterSpaces = new Set(getFighterSpaceIds(state.boardState, fighter));
  const heldByPlayer = target.pickedUpByPlayerId === playerId;
  const onFighterSpace = target.available && fighterSpaces.has(target.spaceId);
  if (!heldByPlayer && !onFighterSpace) {
    return {
      success: false,
      state,
      error: 'Fighter must hold the item token or stand on its board space to activate it',
      code: 'ITEM_TOKEN_NOT_ACCESSIBLE',
    };
  }

  const consumedToken: ItemTokenSlotState = {
    ...target,
    available: false,
    pickedUpByFighterId: fighter.id,
    pickedUpByPlayerId: playerId,
    consumed: true,
  };
  const nextTokens = tokens.map((t) => (t.slotIndex === target.slotIndex ? consumedToken : t));
  const nextMechanicsState: BoardMechanicsRuntimeState = {
    ...(state.boardState.mechanicsState ?? {}),
    itemTokens: nextTokens,
  };

  let fighters = [...state.fighters];
  let decks = state.decks;
  let handZones = state.handZones;

  switch (target.effectKind) {
    case 'COMBAT_BONUS': {
      fighters = fighters.map((f) =>
        f.id === fighter.id
          ? {
              ...f,
              effects: [
                ...f.effects,
                {
                  type: 'itemTokenCombatBonus',
                  value: target.value,
                  duration: 'combat' as const,
                  source: target.tokenId,
                },
              ],
            }
          : f,
      );
      break;
    }
    case 'SCHEME_HEAL': {
      fighters = fighters.map((f) =>
        f.id === fighter.id
          ? { ...f, health: Math.min(f.maxHealth, f.health + target.value) }
          : f,
      );
      break;
    }
    case 'SCHEME_DAMAGE': {
      const victimId = options.targetFighterId;
      const victim = victimId
        ? fighters.find((f) => f.id === victimId && f.ownerId !== playerId && living(f))
        : fighters.find((f) => f.ownerId !== playerId && living(f));
      if (!victim) {
        return {
          success: false,
          state,
          error: 'No valid enemy target for damage item token',
          code: 'NO_VALID_TARGET',
        };
      }
      fighters = fighters.map((f) => {
        if (f.id !== victim.id) return f;
        const hp = Math.max(0, f.health - target.value);
        return { ...f, health: hp, ...(hp <= 0 ? { isDefeated: true } : {}) };
      });
      break;
    }
    case 'SCHEME_DRAW': {
      const deck = state.decks[playerId];
      const hand = state.handZones[playerId];
      if (deck && hand && deck.drawPile.length > 0) {
        const drawn = deck.drawPile.slice(0, target.value);
        const remaining = deck.drawPile.slice(target.value);
        decks = {
          ...state.decks,
          [playerId]: { ...deck, drawPile: remaining, topCard: remaining[0] },
        };
        handZones = {
          ...state.handZones,
          [playerId]: {
            ...hand,
            cards: [...hand.cards, ...drawn.map((c) => ({ ...c, isVisible: false }))],
          },
        };
      }
      break;
    }
    case 'SCHEME_MOVE': {
      fighters = fighters.map((f) =>
        f.id === fighter.id
          ? {
              ...f,
              effects: [
                ...f.effects,
                {
                  type: 'itemTokenMoveBonus',
                  value: target.value,
                  duration: 'turn' as const,
                  source: target.tokenId,
                },
              ],
            }
          : f,
      );
      break;
    }
  }

  const nextState: GameState = {
    ...state,
    fighters,
    decks,
    handZones,
    boardState: {
      ...state.boardState,
      tokens: buildBoardItemTokenMap(state.boardState, nextMechanicsState),
      mechanicsState: nextMechanicsState,
    },
  };

  return {
    success: true,
    state: nextState,
    token: consumedToken,
    bonusApplied: target.value,
    effectApplied: target.effectKind,
  };
}

/** Read one-time Marvel item combat bonus active on `fighter` (cleared at end of combat). */
export function getItemTokenCombatBonus(fighter: Fighter | undefined): number {
  if (!fighter) return 0;
  return fighter.effects.reduce(
    (sum, e) => (e.type === 'itemTokenCombatBonus' ? sum + (e.value ?? 0) : sum),
    0,
  );
}

/** Read one-time Marvel item movement bonus active on `fighter` this turn. */
export function getItemTokenMoveBonus(fighter: Fighter | undefined): number {
  if (!fighter) return 0;
  return fighter.effects.reduce(
    (sum, e) => (e.type === 'itemTokenMoveBonus' ? sum + (e.value ?? 0) : sum),
    0,
  );
}

// ============================================================================
// GROUP 6: Tales to Amaze Co-op Boards (`mcminnville-or`, `point-pleasant`)
// ============================================================================

// --- 6a. McMinnville, OR (8 Alien Fields 1-8 + UFO Threat Track) ---

/** All Alien Fields (1-8) bordering `posOrId` (some spaces border two fields). */
export function getBorderingAlienFields(
  board: MechanicsBoard | null | undefined,
  posOrId: Position | string,
): readonly AlienFieldConfig[] {
  const fields = board?.mechanics?.alienFields;
  if (!fields?.length) return [];
  const sid = resolveSpaceId(board, posOrId);
  if (!sid) return [];
  return fields.filter((f) => f.perimeterSpaces.includes(sid));
}

/** All Alien Fields bordering any space occupied by `fighter`. */
export function getBorderingAlienFieldsForFighter(
  board: MechanicsBoard | null | undefined,
  fighter: Fighter,
): readonly AlienFieldConfig[] {
  const fields = board?.mechanics?.alienFields;
  if (!fields?.length) return [];
  const spaceIds = new Set(getFighterSpaceIds(board, fighter));
  return fields.filter((f) => f.perimeterSpaces.some((sid) => spaceIds.has(sid)));
}

/**
 * Place alien token(s) onto McMinnville Alien Field `fieldId` (1-8).
 * Caps aliens per field at `field.maxAliens` (8); any overflow advances the UFO threat track.
 */
export function placeAlienToken(
  state: GameState,
  fieldId: number,
  count = 1,
): BoardMechanicMutationResult & {
  readonly field?: AlienFieldState;
  readonly threatAdvanced?: number;
} {
  const cfgFields = state.boardState.mechanics?.alienFields;
  if (!cfgFields?.length) {
    return { success: false, state, error: 'Board has no Alien Fields', code: 'NO_ALIEN_FIELDS' };
  }
  const fieldCfg = cfgFields.find((f) => f.id === fieldId);
  if (!fieldCfg) {
    return { success: false, state, error: `Unknown Alien Field ${fieldId}`, code: 'ALIEN_FIELD_NOT_FOUND' };
  }
  if (!Number.isInteger(count) || count < 1) {
    return { success: false, state, error: 'Alien count must be a positive integer', code: 'INVALID_COUNT' };
  }

  const runtime =
    state.boardState.mechanicsState ?? initBoardMechanicsRuntimeState(state.boardState.mechanics)!;
  const fields = runtime.alienFields ?? cfgFields.map((f) => ({ id: f.id, aliens: 0, completed: false }));
  const current = fields.find((f) => f.id === fieldId)!;
  const maxAliens = fieldCfg.maxAliens ?? 8;
  const rawTotal = current.aliens + count;
  const clamped = Math.min(maxAliens, rawTotal);
  const overflow = Math.max(0, rawTotal - maxAliens);
  const updatedField: AlienFieldState = {
    ...current,
    aliens: clamped,
    completed: clamped >= maxAliens ? true : current.completed,
  };

  let nextCoop = runtime.coop ?? {
    threat: 0,
    threatMax: state.boardState.mechanics?.coopConfig?.threatTrackMax ?? 12,
    threatTriggers: 0,
    round: 1,
    active: true,
  };
  if (overflow > 0) {
    const nextThreat = nextCoop.threat + overflow;
    const triggers = Math.floor(nextThreat / nextCoop.threatMax);
    nextCoop = {
      ...nextCoop,
      threat: nextThreat % nextCoop.threatMax,
      threatTriggers: nextCoop.threatTriggers + triggers,
    };
  }

  const nextMechanicsState: BoardMechanicsRuntimeState = {
    ...runtime,
    alienFields: fields.map((f) => (f.id === fieldId ? updatedField : f)),
    coop: nextCoop,
  };

  return {
    success: true,
    state: {
      ...state,
      boardState: { ...state.boardState, mechanicsState: nextMechanicsState },
    },
    field: updatedField,
    threatAdvanced: overflow,
  };
}

/**
 * Remove alien token(s) from Alien Field `fieldId` using a living fighter standing
 * on a space bordering that field (official McMinnville post-maneuver action).
 */
export function removeAlienToken(
  state: GameState,
  fieldId: number,
  fighterId: string,
  count = 1,
): BoardMechanicMutationResult & { readonly field?: AlienFieldState } {
  const cfgFields = state.boardState.mechanics?.alienFields;
  if (!cfgFields?.length) {
    return { success: false, state, error: 'Board has no Alien Fields', code: 'NO_ALIEN_FIELDS' };
  }
  const fighter = state.fighters.find((f) => f.id === fighterId);
  if (!fighter || !living(fighter)) {
    return { success: false, state, error: 'Fighter is not alive on the board', code: 'FIGHTER_NOT_FOUND' };
  }
  const bordering = getBorderingAlienFieldsForFighter(state.boardState, fighter);
  if (!bordering.some((f) => f.id === fieldId)) {
    return {
      success: false,
      state,
      error: `Fighter ${fighter.name} does not border Alien Field ${fieldId}`,
      code: 'OUT_OF_RANGE',
    };
  }

  const runtime =
    state.boardState.mechanicsState ?? initBoardMechanicsRuntimeState(state.boardState.mechanics)!;
  const fields = runtime.alienFields ?? cfgFields.map((f) => ({ id: f.id, aliens: 0, completed: false }));
  const current = fields.find((f) => f.id === fieldId)!;
  if (current.aliens <= 0) {
    return {
      success: false,
      state,
      error: `Alien Field ${fieldId} has no alien tokens to remove`,
      code: 'FIELD_EMPTY',
    };
  }

  const updatedField: AlienFieldState = {
    ...current,
    aliens: Math.max(0, current.aliens - Math.max(1, count)),
    completed: false,
  };
  const nextMechanicsState: BoardMechanicsRuntimeState = {
    ...runtime,
    alienFields: fields.map((f) => (f.id === fieldId ? updatedField : f)),
  };

  return {
    success: true,
    state: {
      ...state,
      boardState: { ...state.boardState, mechanicsState: nextMechanicsState },
    },
    field: updatedField,
  };
}

/**
 * Advance the McMinnville UFO Threat Track at end of round.
 * Default advance = `1 + number of fields containing >= 1 alien` (or explicit `amount`).
 * When threat reaches `threatMax`, triggers UFO progression event and increments `threatTriggers`.
 */
export function advanceUfoThreatTrack(
  state: GameState,
  amount?: number,
): BoardMechanicMutationResult & { readonly threat: number; readonly triggered: boolean } {
  const cfg = state.boardState.mechanics;
  if (!cfg?.alienFields?.length) {
    return {
      success: false,
      state,
      threat: 0,
      triggered: false,
      error: 'Board has no Alien Fields / UFO threat track',
      code: 'NO_ALIEN_FIELDS',
    };
  }
  const runtime = state.boardState.mechanicsState ?? initBoardMechanicsRuntimeState(cfg)!;
  const fields = runtime.alienFields ?? [];
  const coop = runtime.coop ?? {
    threat: 0,
    threatMax: cfg.coopConfig?.threatTrackMax ?? 12,
    threatTriggers: 0,
    round: 1,
    active: true,
  };

  const activeFieldsCount = fields.filter((f) => f.aliens > 0).length;
  const step = amount !== undefined ? Math.max(0, amount) : 1 + activeFieldsCount;
  const total = coop.threat + step;
  const triggered = total >= coop.threatMax;
  const triggersAdded = triggered ? Math.floor(total / coop.threatMax) : 0;
  const nextThreat = total % coop.threatMax;

  const nextCoop: CoopThreatState = {
    ...coop,
    threat: nextThreat,
    threatTriggers: coop.threatTriggers + triggersAdded,
    round: coop.round + 1,
  };

  return {
    success: true,
    state: {
      ...state,
      boardState: {
        ...state.boardState,
        mechanicsState: { ...runtime, coop: nextCoop },
      },
    },
    threat: nextThreat,
    triggered,
  };
}

// --- 6b. Point Pleasant (4 Mothman Bridges 1-4, Doom Tokens, Discard+Activate, Threat Track) ---

/**
 * True if Point Pleasant co-op mode is active and an INTACT Mothman bridge connects `a` and `b`.
 * In competitive mode (`coop.active === false`) or after bridge destruction, bridges do NOT connect spaces.
 */
export function isBridgeConnectionActive(
  board: MechanicsBoard | null | undefined,
  a: Position | string,
  b: Position | string,
): boolean {
  const cfgBridges = board?.mechanics?.bridges;
  if (!cfgBridges?.length) return false;
  if (!board?.mechanicsState?.coop?.active) return false;
  if (board.mechanics?.bridgeRules?.actsAsConnectionWhenIntact === false) return false;
  const idA = resolveSpaceId(board, a);
  const idB = resolveSpaceId(board, b);
  if (!idA || !idB) return false;
  const key = canonicalEdgeKey(idA, idB);
  const cfg = cfgBridges.find((br) => canonicalEdgeKey(br.between[0], br.between[1]) === key);
  if (!cfg) return false;
  const state = board.mechanicsState?.bridges?.find((br) => br.id === cfg.id);
  return state ? !state.destroyed : true;
}

/** Extra neighbour positions reached across INTACT Point Pleasant co-op bridges. */
export function getActiveBridgeNeighbours(
  board: MechanicsBoard | null | undefined,
  pos: Position,
): Position[] {
  const cfgBridges = board?.mechanics?.bridges;
  if (!cfgBridges?.length || !board?.mechanicsState?.coop?.active) return [];
  if (board.mechanics?.bridgeRules?.actsAsConnectionWhenIntact === false) return [];
  const sid = getSpaceIdAt(board, pos);
  if (!sid) return [];
  const out: Position[] = [];
  for (const cfg of cfgBridges) {
    const [u, v] = cfg.between;
    if (u !== sid && v !== sid) continue;
    const st = board.mechanicsState?.bridges?.find((br) => br.id === cfg.id);
    if (st?.destroyed) continue;
    const otherId = u === sid ? v : u;
    const otherPos = findPositionBySpaceId(board, otherId);
    if (otherPos) out.push(otherPos);
  }
  return out;
}

/** Return the lowest-numbered intact Mothman bridge (destroy order 1->2->3->4). */
export function getLowestIntactBridge(
  board: MechanicsBoard | null | undefined,
): MothmanBridgeState | undefined {
  const bridges = board?.mechanicsState?.bridges;
  if (!bridges?.length) return undefined;
  const order = board?.mechanics?.bridgeRules?.destroyOrder ?? [1, 2, 3, 4];
  for (const id of order) {
    const br = bridges.find((b) => b.id === id && !b.destroyed);
    if (br) return br;
  }
  return bridges.find((b) => !b.destroyed);
}

/** True when all Mothman bridges on Point Pleasant have been destroyed. */
export function areAllBridgesDestroyed(state: Pick<GameState, 'boardState'>): boolean {
  const bridges = state.boardState.mechanicsState?.bridges;
  return Boolean(bridges?.length && bridges.every((b) => b.destroyed));
}

/**
 * Place Doom token(s) on Point Pleasant bridge `bridgeId` (1-4).
 * When Doom reaches `maxDoom` (default 8), the bridge is destroyed!
 */
export function addBridgeDoom(
  state: GameState,
  bridgeId: number,
  amount = 1,
): BoardMechanicMutationResult & {
  readonly bridge?: MothmanBridgeState;
  readonly bridgeDestroyed?: boolean;
} {
  const cfg = state.boardState.mechanics;
  const bridgeCfg = cfg?.bridges?.find((b) => b.id === bridgeId);
  if (!bridgeCfg) {
    return { success: false, state, error: `Unknown bridge ${bridgeId}`, code: 'BRIDGE_NOT_FOUND' };
  }
  if (!Number.isInteger(amount) || amount < 1) {
    return { success: false, state, error: 'Doom amount must be a positive integer', code: 'INVALID_AMOUNT' };
  }
  const runtime = state.boardState.mechanicsState ?? initBoardMechanicsRuntimeState(cfg)!;
  const bridges = runtime.bridges ?? [];
  const current = bridges.find((b) => b.id === bridgeId);
  if (!current) {
    return { success: false, state, error: `Bridge ${bridgeId} state missing`, code: 'BRIDGE_NOT_FOUND' };
  }
  if (current.destroyed) {
    return {
      success: false,
      state,
      error: `Bridge ${bridgeId} is already destroyed`,
      code: 'BRIDGE_DESTROYED',
    };
  }

  const threshold = bridgeCfg.maxDoom ?? cfg?.bridgeRules?.maxDoomTokensPerBridge ?? 8;
  const nextDoom = current.doom + amount;
  const bridgeDestroyed = nextDoom >= threshold;
  const updatedBridge: MothmanBridgeState = {
    ...current,
    doom: bridgeDestroyed ? 0 : nextDoom,
    destroyed: bridgeDestroyed,
  };
  const nextBridges = bridges.map((b) => (b.id === bridgeId ? updatedBridge : b));
  const allDestroyed = nextBridges.every((b) => b.destroyed);
  const nextCoop: CoopThreatState | undefined = runtime.coop
    ? { ...runtime.coop, ...(allDestroyed ? { coopLoss: true } : {}) }
    : undefined;

  return {
    success: true,
    state: {
      ...state,
      boardState: {
        ...state.boardState,
        mechanicsState: {
          ...runtime,
          bridges: nextBridges,
          ...(nextCoop ? { coop: nextCoop } : {}),
        },
      },
    },
    bridge: updatedBridge,
    bridgeDestroyed,
  };
}

/**
 * Point Pleasant official Bridge Discard Action:
 * A fighter standing on a space adjacent to an intact bridge discards 1 card from hand
 * to BOTH:
 *   1. Remove up to the card's printed `boostValue` Doom tokens from that bridge, AND
 *   2. Optionally activate that bridge's special effect (`activateBridgeEffect`, default true).
 */
export function discardCardAtBridge(
  state: GameState,
  playerId: string,
  fighterId: string,
  bridgeId: number,
  cardId: string,
  options: { readonly activateBridgeEffect?: boolean } = {},
): BoardMechanicMutationResult & {
  readonly doomRemoved: number;
  readonly bridgeEffectActivated: boolean;
  readonly bridge?: MothmanBridgeState;
} {
  const cfg = state.boardState.mechanics;
  const bridgeCfg = cfg?.bridges?.find((b) => b.id === bridgeId);
  if (!bridgeCfg) {
    return {
      success: false,
      state,
      doomRemoved: 0,
      bridgeEffectActivated: false,
      error: `Unknown bridge ${bridgeId}`,
      code: 'BRIDGE_NOT_FOUND',
    };
  }

  const fighter = state.fighters.find((f) => f.id === fighterId && f.ownerId === playerId);
  if (!fighter || !living(fighter)) {
    return {
      success: false,
      state,
      doomRemoved: 0,
      bridgeEffectActivated: false,
      error: 'Fighter not found or not owned by player',
      code: 'FIGHTER_NOT_FOUND',
    };
  }

  const fighterSpaces = new Set(getFighterSpaceIds(state.boardState, fighter));
  const adjacentToBridge = bridgeCfg.between.some((sid) => fighterSpaces.has(sid));
  if (!adjacentToBridge) {
    return {
      success: false,
      state,
      doomRemoved: 0,
      bridgeEffectActivated: false,
      error: `Fighter ${fighter.name} must stand adjacent to Bridge ${bridgeId} (${bridgeCfg.between.join('/')})`,
      code: 'OUT_OF_RANGE',
    };
  }

  const runtime = state.boardState.mechanicsState ?? initBoardMechanicsRuntimeState(cfg)!;
  const bridges = runtime.bridges ?? [];
  const currentBridge = bridges.find((b) => b.id === bridgeId);
  if (!currentBridge || currentBridge.destroyed) {
    return {
      success: false,
      state,
      doomRemoved: 0,
      bridgeEffectActivated: false,
      error: `Bridge ${bridgeId} is already destroyed`,
      code: 'BRIDGE_DESTROYED',
    };
  }

  const hand = state.handZones[playerId];
  const card = hand?.cards.find((c) => c.id === cardId);
  if (!hand || !card) {
    return {
      success: false,
      state,
      doomRemoved: 0,
      bridgeEffectActivated: false,
      error: 'Card not found in player hand',
      code: 'CARD_NOT_IN_HAND',
    };
  }
  if (isTrick(card) || typeof card.boostValue !== 'number' || !Number.isFinite(card.boostValue) || card.boostValue < 0) {
    return {
      success: false,
      state,
      doomRemoved: 0,
      bridgeEffectActivated: false,
      error: 'Discarded card must have a valid printed BOOST value',
      code: 'BOOST_NO_VALUE',
    };
  }

  // Discard card from hand into discard pile
  let handZones: GameState['handZones'] = {
    ...state.handZones,
    [playerId]: {
      ...hand,
      cards: hand.cards.filter((c) => c.id !== card.id),
    },
  };
  const discardPiles: GameState['discardPiles'] = {
    ...state.discardPiles,
    [playerId]: [...(state.discardPiles[playerId] ?? []), card],
  };

  // 1. Remove BOOST Doom tokens from bridge
  const doomRemoved = Math.min(currentBridge.doom, Math.trunc(card.boostValue));
  const activateEffect = options.activateBridgeEffect !== false;

  // 2. Optionally activate the bridge's special effect
  let fighters = [...state.fighters];
  let decks = state.decks;
  let coop = runtime.coop;

  if (activateEffect) {
    switch (currentBridge.tokenType) {
      case 'Covered Bridge': {
        fighters = fighters.map((f) =>
          f.id === fighter.id
            ? { ...f, health: Math.min(f.maxHealth, f.health + 1) }
            : f,
        );
        break;
      }
      case 'Drawbridge': {
        fighters = fighters.map((f) =>
          f.id === fighter.id
            ? {
                ...f,
                effects: [
                  ...f.effects,
                  {
                    type: 'bridgeMoveBonus',
                    value: 2,
                    duration: 'turn' as const,
                    source: `bridge-${bridgeId}`,
                  },
                ],
              }
            : f,
        );
        break;
      }
      case 'Suspension Bridge': {
        const deck = state.decks[playerId];
        const curHand = handZones[playerId];
        if (deck && curHand && deck.drawPile.length > 0) {
          const [drawn, ...rest] = deck.drawPile;
          decks = {
            ...state.decks,
            [playerId]: { ...deck, drawPile: rest, topCard: rest[0] },
          };
          handZones = {
            ...handZones,
            [playerId]: {
              ...curHand,
              cards: [...curHand.cards, { ...drawn, isVisible: false }],
            },
          };
        }
        break;
      }
      case 'Truss Bridge': {
        if (coop) {
          coop = { ...coop, threat: Math.max(0, coop.threat - 1) };
        }
        break;
      }
    }
  }

  const updatedBridge: MothmanBridgeState = {
    ...currentBridge,
    doom: currentBridge.doom - doomRemoved,
    effectActivatedThisRound: currentBridge.effectActivatedThisRound || activateEffect,
  };

  const nextMechanicsState: BoardMechanicsRuntimeState = {
    ...runtime,
    bridges: bridges.map((b) => (b.id === bridgeId ? updatedBridge : b)),
    ...(coop ? { coop } : {}),
  };

  return {
    success: true,
    state: {
      ...state,
      fighters,
      decks,
      handZones,
      discardPiles,
      boardState: {
        ...state.boardState,
        mechanicsState: nextMechanicsState,
      },
    },
    doomRemoved,
    bridgeEffectActivated: activateEffect,
    bridge: updatedBridge,
  };
}

/**
 * Advance Point Pleasant Mothman Threat Track at end of round:
 *  - Advances by `1 + doom on lowest-numbered intact bridge + extraAmount`.
 *  - When threat reaches `threatMax`, Mothman destroys the lowest-numbered intact bridge
 *    (in order 1->2->3->4), shifts focus to the next intact bridge without carrying Doom
 *    to lower bridges, and flags `coopLoss` if all 4 bridges are destroyed.
 */
export function advanceMothmanThreatTrack(
  state: GameState,
  extraAmount = 0,
): BoardMechanicMutationResult & {
  readonly threat: number;
  readonly destroyedBridgeId?: number;
  readonly allBridgesDestroyed: boolean;
} {
  const cfg = state.boardState.mechanics;
  if (!cfg?.bridges?.length) {
    return {
      success: false,
      state,
      threat: 0,
      allBridgesDestroyed: false,
      error: 'Board has no Mothman bridges',
      code: 'NO_BRIDGES',
    };
  }
  const runtime = state.boardState.mechanicsState ?? initBoardMechanicsRuntimeState(cfg)!;
  const bridges = [...(runtime.bridges ?? [])];
  const coop = runtime.coop ?? {
    threat: 0,
    threatMax: cfg.coopConfig?.threatTrackMax ?? 12,
    threatTriggers: 0,
    round: 1,
    active: true,
  };

  const activeBridge = getLowestIntactBridge({ ...state.boardState, mechanicsState: runtime });
  if (!activeBridge) {
    return {
      success: true,
      state,
      threat: coop.threat,
      allBridgesDestroyed: true,
    };
  }

  const advance = 1 + activeBridge.doom + Math.max(0, extraAmount);
  const nextTotal = coop.threat + advance;
  let destroyedBridgeId: number | undefined;
  let nextThreat = nextTotal;
  let nextTriggers = coop.threatTriggers;

  if (nextTotal >= coop.threatMax) {
    destroyedBridgeId = activeBridge.id;
    nextThreat = nextTotal - coop.threatMax;
    nextTriggers += 1;
    for (let i = 0; i < bridges.length; i++) {
      if (bridges[i].id === activeBridge.id) {
        bridges[i] = { ...bridges[i], doom: 0, destroyed: true };
      }
    }
  }

  // Reset per-round activation flags
  const nextBridges = bridges.map((b) => ({ ...b, effectActivatedThisRound: false }));
  const allDestroyed = nextBridges.every((b) => b.destroyed);
  const nextCoop: CoopThreatState = {
    ...coop,
    threat: nextThreat,
    threatTriggers: nextTriggers,
    round: coop.round + 1,
    ...(allDestroyed ? { coopLoss: true } : {}),
  };

  return {
    success: true,
    state: {
      ...state,
      boardState: {
        ...state.boardState,
        mechanicsState: {
          ...runtime,
          bridges: nextBridges,
          coop: nextCoop,
        },
      },
    },
    threat: nextThreat,
    destroyedBridgeId,
    allBridgesDestroyed: allDestroyed,
  };
}
