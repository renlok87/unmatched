/**
 * Comprehensive unit & integration test suite for ALL 6 Unmatched board special-mechanics
 * groups + 29-board lobby unlock, initialization, and serialization round-trip.
 */
import { resolve } from 'node:path';
import { GameInitializationService } from './services/game-initialization.service';
import { GameStateService } from './game-state.service';
import { GameStatus } from './dto/create-game.dto';
import type { AttackDto, ManeuverDto, PlayDefenseDto } from './dto/gameplay.dto';
import { BOARD_CATALOG, REAL_BOARD_IDS, getBoardCatalogMeta } from './default-board';
import {
  activateItemToken,
  addBridgeDoom,
  advanceMothmanThreatTrack,
  advanceUfoThreatTrack,
  applyConveyorBeltShift,
  areAllBridgesDestroyed,
  canLargeFighterOccupyPair,
  canUseSecretPassage,
  closeHeorotDoor,
  computeConveyorDestination,
  discardCardAtBridge,
  findPositionBySpaceId,
  getAvailableItemTokens,
  getBorderingAlienFields,
  getDeckConnectorBetween,
  getDeckConnectors,
  getFighterOccupiedPositions,
  getHighGroundAttackBonus,
  getLowestIntactBridge,
  hasZoneLineOfSight,
  isBridgeConnectionActive,
  isEdgeBlockedByDoor,
  isLargeFighter,
  isOneWayMoveBlocked,
  openHeorotDoor,
  pickupItemToken,
  placeAlienToken,
  removeAlienToken,
} from './board-mechanics';
import { AdjacencyService } from '../game-engine/engine/adjacency.service';
import { boardDistance, isAdjacent } from '../game-engine/engine/board-topology';
import { AStarService } from '../game-engine/movement/astar.service';
import { canonicalPath, computeReach, reachDistance } from '../game-engine/movement/canonical-path';
import { isFreeEndpoint, isTraversable } from '../game-engine/movement/traversal';
import { GameRulesValidator } from '../game-engine/validators/game-rules.validator';
import {
  CardType,
  EffectTarget,
  EffectTiming,
  EffectType,
  FighterType,
  type Card,
  type CardEffect,
  type Fighter,
  type GameState,
  type Position,
} from '../game-engine/models';
import { s03Engine } from '../test/fixtures/s03-engine.fixture';
import {
  fixtureFiles,
  loadTopologyFixture,
  TOPOLOGY_FIXTURE_DIR,
  TOPOLOGY_MAPS,
  topologyBoardRow,
} from '../../prisma/seed-env-map-boards';

const HERO_FIXTURES: Record<string, any> = {
  arthur: {
    id: 'arthur',
    name: 'King Arthur',
    health: 18,
    movement: 2,
    properties: { attackType: 'melee' },
    sidekicks: [{ name: 'Merlin', health: 7, attackType: 'ranged' }],
  },
  medusa: {
    id: 'medusa',
    name: 'Medusa',
    health: 16,
    movement: 3,
    properties: { attackType: 'ranged' },
    sidekicks: [{ name: 'Harpy', count: 1, health: 1 }],
  },
  trex: {
    id: 'trex',
    name: 'T. Rex',
    fighterType: 'HUGE',
    health: 27,
    movement: 1,
    properties: { attackType: 'melee', hasSidekick: false },
    sidekicks: [],
  },
};

function loadBoardRow(slug: string) {
  const file = resolve(TOPOLOGY_FIXTURE_DIR, `${slug}.topology.json`);
  const { fixture, sha256 } = loadTopologyFixture(file);
  const row = JSON.parse(JSON.stringify(topologyBoardRow(fixture, sha256, file)));
  return { fixture, sha256, row };
}

async function initOnBoard(
  slug: string,
  heroOrder: string[] = ['arthur', 'medusa'],
): Promise<GameState> {
  const { row } = loadBoardRow(slug);
  const prisma = {
    game: { findUnique: async () => ({ boardId: row.id }) },
    board: { findUnique: async () => row },
    gamePlayer: {
      findMany: async () =>
        heroOrder.map((heroId, seatOrder) => ({
          heroId,
          seatOrder,
          userId: `seat-${seatOrder}`,
        })),
    },
    hero: {
      findUnique: async ({ where }: any) => ({
        ...HERO_FIXTURES[where.id],
        cards: [
          {
            id: `${where.id}-card`,
            name: 'Strike',
            nameEn: 'Strike',
            nameRu: 'Удар',
            cardType: 'VERSATILE',
            attackValue: 3,
            defenseValue: 2,
            boostValue: 2,
            count: 30,
            effects: [],
          },
        ],
      }),
    },
  };
  const service = new GameInitializationService(
    prisma as any,
    { saveState: async () => undefined } as any,
  );
  return service.initializeGameState(`mech-${slug}`);
}

const posOf = (state: GameState, spaceId: string): Position => {
  const pos = findPositionBySpaceId(state.boardState, spaceId);
  if (!pos) throw new Error(`Space ${spaceId} not found on board`);
  return pos;
};

function placeFighters(
  state: GameState,
  spots: Record<string, string | { primary: string; secondary?: string; isLarge?: boolean }>,
): GameState {
  const fighters: Fighter[] = state.fighters
    .filter((f) => f.id in spots)
    .map((f) => {
      const spec = spots[f.id];
      if (typeof spec === 'string') {
        return { ...f, position: posOf(state, spec), secondaryPosition: undefined };
      }
      return {
        ...f,
        position: posOf(state, spec.primary),
        ...(spec.secondary ? { secondaryPosition: posOf(state, spec.secondary) } : { secondaryPosition: undefined }),
        ...(spec.isLarge !== undefined ? { isLarge: spec.isLarge } : {}),
      };
    });
  return { ...state, fighters };
}

const ctx = (state: GameState, userId = 'seat-0') => ({
  gameId: state.gameId,
  userId,
  currentState: state,
});

async function runManeuver(
  state: GameState,
  fighterId: string,
  path: Position[],
  userId = 'seat-0',
) {
  const { executor } = s03Engine();
  const begun = await executor.executeBeginManeuver(
    { gameId: state.gameId, expectedSequenceNumber: state.sequenceNumber },
    ctx(state, userId),
  );
  expect(begun.success).toBe(true);
  const dto: ManeuverDto = {
    gameId: state.gameId,
    maneuverId: begun.gameState!.metadata.pendingManeuver!.id,
    moves: [{ fighterId, path }],
  };
  return executor.executeManeuver(dto, ctx(begun.gameState!, userId));
}

// ============================================================================
// 0. All-29 Lobby Unlock, Catalog Metadata & Serialization Round-Trip
// ============================================================================

describe('All-29 boards unlock, initialization & serialization', () => {
  it('unlocks all 29 official boards with complete wave, trayPreset, and coop metadata', () => {
    expect(TOPOLOGY_MAPS).toHaveLength(29);
    expect(BOARD_CATALOG).toHaveLength(29);
    expect(REAL_BOARD_IDS).toHaveLength(29);
    expect(new Set(REAL_BOARD_IDS).size).toBe(29);
    expect(fixtureFiles()).toHaveLength(29);

    const lgBoards = BOARD_CATALOG.filter((b) => b.trayPreset === 'T2-LG');
    expect(lgBoards.map((b) => b.slug).sort()).toEqual(['mcminnville-or', 'point-pleasant']);
    expect(lgBoards.every((b) => b.isCoop && b.boardSize.sizeClass === 'lg')).toBe(true);

    for (const slug of TOPOLOGY_MAPS) {
      const meta = getBoardCatalogMeta(slug);
      expect(meta).toBeDefined();
      expect(meta!.nameRu.length).toBeGreaterThan(0);
      expect(getBoardCatalogMeta(meta!.id)).toEqual(meta);
    }
  });

  it('initializes every single one of the 29 boards cleanly with exact layoutFrame via GameInitializationService', async () => {
    for (const slug of TOPOLOGY_MAPS) {
      const state = await initOnBoard(slug);
      const meta = getBoardCatalogMeta(slug)!;
      expect(state.boardState.width).toBeGreaterThanOrEqual(2);
      expect(state.boardState.height).toBeGreaterThanOrEqual(2);
      expect(state.fighters.length).toBeGreaterThanOrEqual(2);
      expect(state.boardState.layoutFrame).toBeDefined();
      expect(state.boardState.layoutFrame!.srcSize).toEqual([
        meta.boardSize.widthPx,
        meta.boardSize.heightPx,
      ]);
      expect(state.boardState.layoutFrame!.uuPerPx).toBeCloseTo(2 / 3, 6);
      expect(state.boardState.layoutFrame!.spaceRadiusPx).toBeGreaterThan(0);
    }
  });

  it('preserves board mechanics, runtime state, layoutFrame, and Large fighter footprint across serialize/deserialize', async () => {
    const state = await initOnBoard('heorot', ['trex', 'arthur']);
    const closed = closeHeorotDoor(state, 'door-west');
    expect(closed.success).toBe(true);

    const service = new GameStateService(
      { game: { findUnique: async () => ({ status: GameStatus.IN_PROGRESS, version: 1 }) } } as any,
      {} as any,
    );
    const wire = JSON.parse(JSON.stringify(service.serialize(closed.state)));
    const restored = service.deserialize(wire);

    expect(restored.boardState.layoutFrame).toEqual({
      srcSize: [1337, 742],
      uuPerPx: expect.any(Number),
      spaceRadiusPx: 65,
    });
    expect(restored.boardState.mechanics?.doors?.tokens).toBe(3);
    expect(restored.boardState.mechanicsState?.doors?.tokensInPool).toBe(2);
    expect(restored.boardState.mechanicsState?.doors?.closedDoorways['door-west']).toBe(true);

    const trex = restored.fighters.find((f) => f.id === 'f-0-hero')!;
    expect(trex.isLarge).toBe(true);
    expect(trex.secondaryPosition).toBeDefined();
  });
});

// ============================================================================
// Group 1 — Secret Passages (`baskerville-manor`, `soho`, `king-solomons-mine`)
// ============================================================================

describe('Group 1 — Secret Passages (baskerville-manor, soho, king-solomons-mine)', () => {
  it.each([
    ['baskerville-manor', 'B01', 'B26'],
    ['soho', 'SO02', 'SO25'],
    ['king-solomons-mine', 'KS01', 'KS24'],
  ])('%s: keyhole %s -> %s takes 1 movement, but is NOT adjacent for combat or effects', async (slug, fromId, toId) => {
    const base = await initOnBoard(slug);
    const state = placeFighters(base, { 'f-0-hero': fromId, 'f-1-hero': toId });
    const aPos = posOf(state, fromId);
    const bPos = posOf(state, toId);

    // 1. Not adjacent in the topology graph
    expect(isAdjacent(state.boardState, aPos, bPos)).toBe(false);
    expect(canUseSecretPassage(state.boardState, aPos, bPos, state.fighters[0])).toBe(true);

    // 2. Reachable in 1 movement point via computeReach, canonicalPath, A*, and executeManeuver
    const open = placeFighters(base, { 'f-0-hero': fromId });
    const reach = computeReach(open, 'f-0-hero', 1);
    expect(reachDistance(reach, bPos)).toBe(1);
    expect(canonicalPath(reach, open, bPos)).toEqual([bPos]);

    const astar = new AStarService();
    const astarRes = astar.findPath(open, 'f-0-hero', aPos, bPos, 1);
    expect(astarRes).toMatchObject({ exists: true, cost: 1, path: [aPos, bPos] });

    const moved = await runManeuver(open, 'f-0-hero', [bPos]);
    expect(moved.success).toBe(true);
    expect(moved.gameState!.fighters.find((f) => f.id === 'f-0-hero')!.position).toEqual(bPos);

    // 3. NOT adjacent for melee attacks
    const { executor, effects } = s03Engine();
    const atkCard = state.handZones['seat-0'].cards[0].id;
    const meleeRes = await executor.executeAttack(
      { gameId: state.gameId, attackerId: 'f-0-hero', targetId: 'f-1-hero', cardId: atkCard } as AttackDto,
      ctx(state, 'seat-0'),
    );
    expect(meleeRes.success).toBe(false);

    // 4. NOT adjacent for ranged attacks (when zones don't overlap)
    const rangedState = {
      ...state,
      fighters: state.fighters.map((f) => (f.id === 'f-0-hero' ? { ...f, attackType: 'ranged' as const } : f)),
    };
    const rangedRes = await executor.executeAttack(
      { gameId: rangedState.gameId, attackerId: 'f-0-hero', targetId: 'f-1-hero', cardId: atkCard } as AttackDto,
      ctx(rangedState, 'seat-0'),
    );
    expect(rangedRes.success).toBe(false);

    // 5. NOT adjacent for "adjacent fighter" card effects
    const dmgAdj: CardEffect = {
      id: 'sp-adj-dmg',
      type: EffectType.DAMAGE,
      timing: EffectTiming.ON_PLAY,
      value: 2,
      target: EffectTarget.ENEMIES_ADJACENT_TO_SELF,
    } as CardEffect;
    const scheme: Card = {
      id: 'sp-scheme',
      cardId: 'sp-scheme',
      name: 'Shockwave',
      nameEn: 'Shockwave',
      nameRu: 'Волна',
      cardType: CardType.SCHEME,
      effects: [dmgAdj],
    } as Card;
    const fx = await effects.executeOnPlayEffects(state, scheme, 'seat-0');
    expect(fx.state.fighters.find((f) => f.id === 'f-1-hero')!.health).toBe(16);
  });

  it('Large fighter CANNOT use secret passages (King Solomon Mine & Baskerville Manor)', async () => {
    const base = await initOnBoard('king-solomons-mine', ['trex', 'arthur']);
    const state = placeFighters(base, {
      'f-0-hero': { primary: 'KS01', secondary: 'KS02', isLarge: true },
    });
    const trex = state.fighters[0];
    const dest = posOf(state, 'KS24');

    expect(isLargeFighter(trex)).toBe(true);
    expect(canUseSecretPassage(state.boardState, posOf(state, 'KS01'), dest, trex)).toBe(false);

    const reach = computeReach(state, 'f-0-hero', 1);
    expect(reachDistance(reach, dest)).toBeUndefined();

    const validator = new GameRulesValidator(new AdjacencyService());
    const v = validator.validateManeuver(state, 'f-0-hero', undefined, [dest], 'seat-0');
    expect(v.valid).toBe(false);
    expect(v.code).toBe('INVALID_STEP');
  });
});

// ============================================================================
// Group 2 — Heorot Doors (`heorot`)
// ============================================================================

describe('Group 2 — Heorot Doors (heorot)', () => {
  it('initializes with 4 doorways OPEN and 3 portable door tokens in pool', async () => {
    const state = await initOnBoard('heorot');
    expect(state.boardState.mechanics?.doors?.tokens).toBe(3);
    expect(state.boardState.mechanics?.doors?.hallEntrances).toBe(4);
    expect(state.boardState.mechanics?.doors?.startClosed).toBe(0);
    expect(state.boardState.mechanicsState?.doors?.tokensInPool).toBe(3);
    expect(Object.values(state.boardState.mechanicsState!.doors!.closedDoorways)).toEqual([
      false,
      false,
      false,
      false,
    ]);
  });

  it('supports closing up to 3 doors for 0 movement, enforces pool exhaustion & relocation, and costs 1 movement to open', async () => {
    let state = await initOnBoard('heorot');

    // Close 3 doorways -> pool drops 3 -> 2 -> 1 -> 0
    for (const [dwId, expectedPool] of [
      ['door-west', 2],
      ['door-north', 1],
      ['door-south', 0],
    ] as const) {
      const res = closeHeorotDoor(state, dwId);
      expect(res.success).toBe(true);
      state = res.state;
      expect(state.boardState.mechanicsState?.doors?.tokensInPool).toBe(expectedPool);
      expect(state.boardState.mechanicsState?.doors?.closedDoorways[dwId]).toBe(true);
    }

    // Pool empty: closing 4th doorway without relocation fails with DOOR_POOL_EMPTY
    const fail4th = closeHeorotDoor(state, 'door-east');
    expect(fail4th.success).toBe(false);
    expect(fail4th.code).toBe('DOOR_POOL_EMPTY');

    // Relocating from door-north -> door-east succeeds, keeping pool at 0
    const relocated = closeHeorotDoor(state, 'door-east', {
      relocateFromDoorwayId: 'door-north',
    });
    expect(relocated.success).toBe(true);
    state = relocated.state;
    expect(state.boardState.mechanicsState?.doors?.tokensInPool).toBe(0);
    expect(state.boardState.mechanicsState?.doors?.closedDoorways['door-north']).toBe(false);
    expect(state.boardState.mechanicsState?.doors?.closedDoorways['door-east']).toBe(true);

    // Opening door-west with 0 movement fails; with 1 movement succeeds & returns token to pool
    const noMove = openHeorotDoor(state, 'door-west', { availableMovement: 0 });
    expect(noMove.success).toBe(false);
    expect(noMove.code).toBe('NOT_ENOUGH_MOVEMENT');

    const opened = openHeorotDoor(state, 'door-west', { availableMovement: 1 });
    expect(opened.success).toBe(true);
    expect(opened.movementCost).toBe(1);
    expect(opened.state.boardState.mechanicsState?.doors?.tokensInPool).toBe(1);
    expect(opened.state.boardState.mechanicsState?.doors?.closedDoorways['door-west']).toBe(false);
  });

  it('closed door blocks movement, adjacency, melee attacks, AND ranged/zone Line-of-Sight across its doorEdges', async () => {
    const base = await initOnBoard('heorot');
    // HE11 (outside door-west, gray+yellow) <-> HE12 (inside door-west, gray+yellow)
    const openState = placeFighters(base, { 'f-0-hero': 'HE11', 'f-1-hero': 'HE12' });
    const p11 = posOf(openState, 'HE11');
    const p12 = posOf(openState, 'HE12');
    const adjacency = new AdjacencyService();

    // While OPEN: adjacent, same zone LoS, melee & ranged attacks allowed
    expect(isAdjacent(openState.boardState, p11, p12)).toBe(true);
    expect(adjacency.isInSameZone(openState, p11, p12)).toBe(true);
    expect(hasZoneLineOfSight(openState.boardState, p11, p12)).toBe(true);

    // Close door-west
    const closedState = closeHeorotDoor(openState, 'door-west', { fighterId: 'f-0-hero' }).state;

    // 1. Edge & adjacency severed
    expect(isEdgeBlockedByDoor(closedState.boardState, p11, p12)).toBe(true);
    expect(isAdjacent(closedState.boardState, p11, p12)).toBe(false);

    // 2. Movement across closed doorway blocked
    const moveOnly = placeFighters(closedState, { 'f-0-hero': 'HE11' });
    const mv = await runManeuver(moveOnly, 'f-0-hero', [p12]);
    expect(mv.success).toBe(false);

    // 3. Melee attack across closed doorway blocked
    const { executor } = s03Engine();
    const atkCard = closedState.handZones['seat-0'].cards[0].id;
    const meleeBlocked = await executor.executeAttack(
      { gameId: closedState.gameId, attackerId: 'f-0-hero', targetId: 'f-1-hero', cardId: atkCard } as AttackDto,
      ctx(closedState, 'seat-0'),
    );
    expect(meleeBlocked.success).toBe(false);

    // 4. Ranged attack & zone Line-of-Sight across closed doorway blocked (even though HE11 & HE12 share gray & yellow!)
    expect(adjacency.isInSameZone(closedState, p11, p12)).toBe(false);
    const rangedClosed = {
      ...closedState,
      fighters: closedState.fighters.map((f) => (f.id === 'f-0-hero' ? { ...f, attackType: 'ranged' as const } : f)),
    };
    const rangedBlocked = await executor.executeAttack(
      { gameId: rangedClosed.gameId, attackerId: 'f-0-hero', targetId: 'f-1-hero', cardId: atkCard } as AttackDto,
      ctx(rangedClosed, 'seat-0'),
    );
    expect(rangedBlocked.success).toBe(false);

    // 5. Re-opening via executeToggleDoor restores ranged LoS & attack!
    const toggled = await executor.executeToggleDoor(
      { gameId: rangedClosed.gameId, x: p11.x, y: p11.y, doorwayId: 'door-west' },
      ctx(rangedClosed, 'seat-0'),
    );
    expect(toggled.success).toBe(true);
    expect(isAdjacent(toggled.gameState!.boardState, p11, p12)).toBe(true);
    expect(adjacency.isInSameZone(toggled.gameState!, p11, p12)).toBe(true);
  });
});

// ============================================================================
// Group 3 — Directional & Special Transitions
// ============================================================================

describe('Group 3a — Hanging Gardens High Ground (+1 uncancellable by Feint)', () => {
  it('grants +1 attack bonus along highGroundArrows (HG02->HG03), NOT in reverse, and CANNOT be cancelled by Feint', async () => {
    const base = await initOnBoard('hanging-gardens');
    // HG02 -> HG03 is a highGroundArrow (+1)
    const state = placeFighters(base, { 'f-0-hero': 'HG02', 'f-1-hero': 'HG03' });
    expect(getHighGroundAttackBonus(state.boardState, state.fighters[0], state.fighters[1])).toBe(1);
    expect(getHighGroundAttackBonus(state.boardState, state.fighters[1], state.fighters[0])).toBe(0);

    // Bidirectional movement along HG02 <-> HG03 still allowed
    const moveUp = placeFighters(base, { 'f-0-hero': 'HG03' });
    const mv = await runManeuver(moveUp, 'f-0-hero', [posOf(base, 'HG02')]);
    expect(mv.success).toBe(true);

    // Full combat WITH Feint (CANCEL_EFFECTS) on defender:
    // Attacker plays printed 3 (+ card effect +2 that Feint cancels).
    // Defender plays Feint (defenseValue 2 + CANCEL_EFFECTS on ON_REVEAL).
    // Expected: card effect cancelled, High Ground +1 STILL APPLIES -> finalAttack = 3 + 1 = 4 vs defense 2 -> 2 damage!
    const attackWithEffect: Card = {
      id: 'hg-atk',
      cardId: 'hg-atk',
      name: 'Plunging Strike',
      nameEn: 'Plunging Strike',
      nameRu: 'Удар сверху',
      cardType: CardType.ATTACK,
      attackValue: 3,
      effects: [
        {
          id: 'atk-bonus',
          type: EffectType.MODIFY_ATTACK,
          timing: EffectTiming.DURING_COMBAT,
          value: 2,
          target: EffectTarget.SELF,
        } as CardEffect,
      ],
    };
    const feintCard: Card = {
      id: 'hg-feint',
      cardId: 'hg-feint',
      name: 'Feint',
      nameEn: 'Feint',
      nameRu: 'Финт',
      cardType: CardType.VERSATILE,
      attackValue: 2,
      defenseValue: 2,
      effects: [
        {
          id: 'feint-cancel',
          type: EffectType.CANCEL_EFFECTS,
          timing: EffectTiming.ON_REVEAL,
          target: EffectTarget.OPPOSING_FIGHTER,
        } as CardEffect,
      ],
    };

    const combatReady: GameState = {
      ...state,
      handZones: {
        'seat-0': { cards: [{ ...attackWithEffect, isVisible: false }], maxSize: 7 },
        'seat-1': { cards: [{ ...feintCard, isVisible: false }], maxSize: 7 },
      },
    };

    const { executor } = s03Engine();
    const atk = await executor.executeAttack(
      { gameId: combatReady.gameId, attackerId: 'f-0-hero', targetId: 'f-1-hero', cardId: 'hg-atk' } as AttackDto,
      ctx(combatReady, 'seat-0'),
    );
    expect(atk.success).toBe(true);

    const def = await executor.executePlayDefense(
      { gameId: combatReady.gameId, cardId: 'hg-feint' } as PlayDefenseDto,
      ctx(atk.gameState!, 'seat-1'),
    );
    expect(def.success).toBe(true);

    const resolved = await executor.executeResolveCombat(
      { gameId: combatReady.gameId },
      ctx(def.gameState!, 'seat-0'),
    );
    expect(resolved.success).toBe(true);
    const last = resolved.gameState!.metadata.lastCombat!;
    expect(last.attackerCardCancelled).toBe(true);
    expect(last.finalAttack).toBe(4); // 3 printed + 1 High Ground (Feint cancelled the +2 card effect, NOT High Ground!)
    expect(last.finalDefense).toBe(2);
    expect(last.defenderDamage).toBe(2);
  });
});

describe('Group 3b — One-Way Drops (raptor-paddock & kaer-morhen)', () => {
  it('raptor-paddock: allows forward drop RP03->RP11, blocks reverse move RP11->RP03, keeps melee bidirectional', async () => {
    const base = await initOnBoard('raptor-paddock');
    const p03 = posOf(base, 'RP03');
    const p11 = posOf(base, 'RP11');

    // Forward move RP03 -> RP11 succeeds
    const fwdState = placeFighters(base, { 'f-0-hero': 'RP03' });
    const reachFwd = computeReach(fwdState, 'f-0-hero', 1);
    expect(reachDistance(reachFwd, p11)).toBe(1);
    expect(canonicalPath(reachFwd, fwdState, p11)).toEqual([p11]);
    expect((await runManeuver(fwdState, 'f-0-hero', [p11])).success).toBe(true);

    // Reverse move RP11 -> RP03 blocked for normal fighter
    const revState = placeFighters(base, { 'f-0-hero': 'RP11' });
    expect(isOneWayMoveBlocked(revState.boardState, p11, p03, revState.fighters[0])).toBe(true);
    expect((await runManeuver(revState, 'f-0-hero', [p03])).success).toBe(false);

    // Adjacency & melee attack RP11 -> RP03 remain bidirectional!
    const combatState = placeFighters(base, { 'f-0-hero': 'RP11', 'f-1-hero': 'RP03' });
    expect(isAdjacent(combatState.boardState, p11, p03)).toBe(true);
    const atkCard = combatState.handZones['seat-0'].cards[0].id;
    const melee = await s03Engine().executor.executeAttack(
      { gameId: combatState.gameId, attackerId: 'f-0-hero', targetId: 'f-1-hero', cardId: atkCard } as AttackDto,
      ctx(combatState, 'seat-0'),
    );
    expect(melee.success).toBe(true);
  });

  it('kaer-morhen: normal fighter blocked going up KM12->KM01, Large fighter IGNORES one-way drop restrictions', async () => {
    const normalBase = await initOnBoard('kaer-morhen', ['arthur', 'medusa']);
    const p01 = posOf(normalBase, 'KM01');
    const p12 = posOf(normalBase, 'KM12');

    // Normal fighter blocked moving uphill KM12 -> KM01
    const normalRev = placeFighters(normalBase, { 'f-0-hero': 'KM12' });
    expect((await runManeuver(normalRev, 'f-0-hero', [p01])).success).toBe(false);

    // Large fighter (T. Rex) ignores one-way restriction and moves uphill KM12 -> KM01!
    const largeBase = await initOnBoard('kaer-morhen', ['trex', 'medusa']);
    const largeRev = placeFighters(largeBase, {
      'f-0-hero': { primary: 'KM12', secondary: 'KM13', isLarge: true },
    });
    expect(isOneWayMoveBlocked(largeRev.boardState, p12, p01, largeRev.fighters[0])).toBe(false);
    const movedLarge = await runManeuver(largeRev, 'f-0-hero', [p01]);
    expect(movedLarge.success).toBe(true);
    expect(movedLarge.gameState!.fighters.find((f) => f.id === 'f-0-hero')!.position).toEqual(p01);
  });
});

describe('Group 3c — Naglfar Deck Connectors (naglfar)', () => {
  it('all 4 colored vertical deck connectors are bidirectional and adjacent for movement, melee, and effects', async () => {
    const base = await initOnBoard('naglfar');
    const connectors = getDeckConnectors(base.boardState);
    expect(connectors).toHaveLength(4);

    for (const dc of connectors) {
      const pu = posOf(base, dc.upperSpace);
      const pl = posOf(base, dc.lowerSpace);
      expect(getDeckConnectorBetween(base.boardState, pu, pl)?.id).toBe(dc.id);
      expect(isAdjacent(base.boardState, pu, pl)).toBe(true);
      expect(isAdjacent(base.boardState, pl, pu)).toBe(true);
      expect(boardDistance(base.boardState, pu, pl)).toBe(1);
    }

    // Melee attack across star-magenta (NG06 <-> NG16)
    const state = placeFighters(base, { 'f-0-hero': 'NG06', 'f-1-hero': 'NG16' });
    const atkCard = state.handZones['seat-0'].cards[0].id;
    const melee = await s03Engine().executor.executeAttack(
      { gameId: state.gameId, attackerId: 'f-0-hero', targetId: 'f-1-hero', cardId: atkCard } as AttackDto,
      ctx(state, 'seat-0'),
    );
    expect(melee.success).toBe(true);
  });
});

describe("Group 3d — Santa's Workshop Conveyor Belt + One-Way Drops (santas-workshop)", () => {
  it('shifts consecutive non-Large fighters simultaneously toward empty yellow gift bin at end of turn, while Large fighters are immune', async () => {
    const base = await initOnBoard('santas-workshop', ['arthur', 'trex']);
    // Place Arthur on SW34 (catapult), Merlin on SW33, T. Rex (Large) on SW32, Harpy/helper on SW31
    const state: GameState = {
      ...base,
      fighters: [
        { ...base.fighters.find((f) => f.id === 'f-0-hero')!, position: posOf(base, 'SW34') },
        { ...base.fighters.find((f) => f.id === 'f-0-sk0')!, position: posOf(base, 'SW33') },
        {
          ...base.fighters.find((f) => f.id === 'f-1-hero')!,
          position: posOf(base, 'SW32'),
          secondaryPosition: posOf(base, 'SW25'),
          isLarge: true,
        },
        {
          id: 'extra-small',
          ownerId: 'seat-0',
          heroId: 'arthur',
          name: 'Elf',
          type: FighterType.MINION,
          health: 1,
          maxHealth: 1,
          position: posOf(base, 'SW31'),
          effects: [],
          hasSidekick: false,
          movement: 2,
          attackType: 'melee',
        },
      ],
    };

    // Large fighter computeConveyorDestination -> null (immune)
    expect(computeConveyorDestination(state, 'f-1-hero')).toBeNull();

    const { state: shifted, moved } = applyConveyorBeltShift(state);
    // Arthur on SW34 -> catapulted to an empty yellow gift-bin space!
    const arthurMove = moved.find((m) => m.fighterId === 'f-0-hero')!;
    expect(arthurMove.catapulted).toBe(true);
    const landedCell = shifted.boardState.cells[arthurMove.to.y][arthurMove.to.x];
    expect(landedCell.zones).toContain('yellow');

    // Merlin on SW33 -> shifted simultaneously into newly vacated SW34!
    expect(shifted.fighters.find((f) => f.id === 'f-0-sk0')!.position).toEqual(posOf(base, 'SW34'));

    // T. Rex (Large) on SW32 -> IMMUNE, stayed on SW32!
    expect(shifted.fighters.find((f) => f.id === 'f-1-hero')!.position).toEqual(posOf(base, 'SW32'));

    // Elf on SW31 -> blocked by immune T. Rex on SW32, stayed on SW31!
    expect(shifted.fighters.find((f) => f.id === 'extra-small')!.position).toEqual(posOf(base, 'SW31'));

    // Also verify TurnLifecycleHandler triggers conveyor shift automatically on endTurn!
    const endTurnReady: GameState = {
      ...placeFighters(base, { 'f-0-hero': 'SW16', 'f-1-hero': 'SW08' }),
      metadata: { ...base.metadata, actionsRemaining: 0 },
    };
    const ended = await s03Engine().executor.executeEndTurn(
      { gameId: endTurnReady.gameId },
      ctx(endTurnReady, 'seat-0'),
    );
    expect(ended.success).toBe(true);
    expect(ended.gameState!.fighters.find((f) => f.id === 'f-0-hero')!.position).toEqual(
      posOf(base, 'SW24'),
    );

    // One-way drops on Santa's Workshop: SW01 -> SW08 allowed, SW08 -> SW01 blocked
    const dropRev = placeFighters(base, { 'f-0-hero': 'SW08' });
    expect((await runManeuver(dropRev, 'f-0-hero', [posOf(base, 'SW01')])).success).toBe(false);
  });
});

// ============================================================================
// Group 4 — Marvel Battlefield Item Tokens (all 5 Marvel maps)
// ============================================================================

describe('Group 4 — Marvel Battlefield Item Tokens', () => {
  it.each(['hells-kitchen', 'helicarrier', 'navy-pier', 'sanctum-sanctorum', 'the-raft'])(
    '%s initializes 6 item tokens (3 combat + 3 scheme) mirrored onto boardState.tokens',
    async (slug) => {
      const state = await initOnBoard(slug);
      const tokens = getAvailableItemTokens(state.boardState);
      expect(tokens).toHaveLength(6);
      expect(tokens.filter((t) => t.kind === 'combat')).toHaveLength(3);
      expect(tokens.filter((t) => t.kind === 'scheme')).toHaveLength(3);
      expect(Object.keys(state.boardState.tokens)).toHaveLength(6);
    },
  );

  it("Hell's Kitchen: pickup & one-time combat/scheme item activation + permanent discard", async () => {
    const base = await initOnBoard('hells-kitchen');
    // HK03 is combat (+2), HK10 is scheme (damage 1), HK12 is scheme (heal 2)
    // Put attacker on HK03, defender adjacent on HK02 (HK03 links: HK02, HK08, HK09, HK10)
    const combatSlot = base.boardState.mechanicsState!.itemTokens!.find((t) => t.spaceId === 'HK03')!;
    const healSlot = base.boardState.mechanicsState!.itemTokens!.find((t) => t.effectKind === 'SCHEME_HEAL')!;

    // Fighter NOT on HK03 cannot pick up HK03 token
    const away = placeFighters(base, { 'f-0-hero': 'HK01', 'f-1-hero': 'HK02' });
    const badPick = pickupItemToken(away, 'f-0-hero', combatSlot.slotIndex);
    expect(badPick.success).toBe(false);
    expect(badPick.code).toBe('FIGHTER_NOT_ON_TOKEN_SPACE');

    // Fighter ON HK03 picks up & activates combat item token -> +2 in production combat!
    const onToken = placeFighters(base, { 'f-0-hero': 'HK03', 'f-1-hero': 'HK02' });
    const picked = pickupItemToken(onToken, 'f-0-hero', combatSlot.slotIndex);
    expect(picked.success).toBe(true);
    expect(getAvailableItemTokens(picked.state.boardState)).toHaveLength(5);

    const activated = activateItemToken(picked.state, 'seat-0', 'f-0-hero', combatSlot.tokenId);
    expect(activated.success).toBe(true);
    expect(activated.bonusApplied).toBe(2);

    // Cannot reuse a consumed item token!
    const reuse = activateItemToken(activated.state, 'seat-0', 'f-0-hero', combatSlot.tokenId);
    expect(reuse.success).toBe(false);
    expect(reuse.code).toBe('ITEM_TOKEN_ALREADY_CONSUMED');

    // Execute real combat: printed attack 3 + 2 item token = 5 vs defense 2 -> 3 damage!
    const { executor } = s03Engine();
    const atkCard = activated.state.handZones['seat-0'].cards[0].id;
    const defCard = activated.state.handZones['seat-1'].cards[0].id;
    const atk = await executor.executeAttack(
      { gameId: activated.state.gameId, attackerId: 'f-0-hero', targetId: 'f-1-hero', cardId: atkCard } as AttackDto,
      ctx(activated.state, 'seat-0'),
    );
    expect(atk.success).toBe(true);
    const def = await executor.executePlayDefense(
      { gameId: activated.state.gameId, cardId: defCard } as PlayDefenseDto,
      ctx(atk.gameState!, 'seat-1'),
    );
    const res = await executor.executeResolveCombat(
      { gameId: activated.state.gameId },
      ctx(def.gameState!, 'seat-0'),
    );
    expect(res.success).toBe(true);
    expect(res.gameState!.metadata.lastCombat!.finalAttack).toBe(5);
    expect(res.gameState!.metadata.lastCombat!.defenderDamage).toBe(3);
    // Combat-duration item bonus cleared after combat
    expect(
      res.gameState!.fighters.find((f) => f.id === 'f-0-hero')!.effects.some((e) => e.type === 'itemTokenCombatBonus'),
    ).toBe(false);

    // Scheme item token (Heal 2) directly activated from space
    const wounded: GameState = {
      ...placeFighters(base, { 'f-0-hero': healSlot.spaceId, 'f-1-hero': 'HK01' }),
      fighters: placeFighters(base, { 'f-0-hero': healSlot.spaceId, 'f-1-hero': 'HK01' }).fighters.map((f) =>
        f.id === 'f-0-hero' ? { ...f, health: 10 } : f,
      ),
    };
    const healed = activateItemToken(wounded, 'seat-0', 'f-0-hero', healSlot.slotIndex);
    expect(healed.success).toBe(true);
    expect(healed.state.fighters.find((f) => f.id === 'f-0-hero')!.health).toBe(12);
    expect(getAvailableItemTokens(healed.state.boardState)).toHaveLength(5);
  });
});

// ============================================================================
// Group 5 — Large Fighter 2-Space Occupancy (`t-rex-paddock` + general)
// ============================================================================

describe('Group 5 — Large Fighter 2-Space Occupancy (t-rex-paddock)', () => {
  it('occupies 2 connected spaces, blocks both spaces, shifts footprint on maneuver, and has reach-2 from either space', async () => {
    const base = await initOnBoard('t-rex-paddock', ['trex', 'arthur']);
    const trex = base.fighters.find((f) => f.id === 'f-0-hero')!;
    expect(trex.isLarge).toBe(true);
    expect(trex.secondaryPosition).toBeDefined();
    expect(getFighterOccupiedPositions(trex)).toHaveLength(2);
    expect(isAdjacent(base.boardState, trex.position, trex.secondaryPosition!)).toBe(true);

    // Verify canLargeFighterOccupyPair rejects disconnected spaces and accepts adjacent free pair
    const s1 = posOf(base, 'TR01');
    const s2 = posOf(base, 'TR02');
    const far = posOf(base, 'TR26');
    const empty = { ...base, fighters: [] };
    expect(canLargeFighterOccupyPair(empty, 'f-0-hero', s1, s2, isAdjacent)).toBe(true);
    expect(canLargeFighterOccupyPair(empty, 'f-0-hero', s1, far, isAdjacent)).toBe(false);

    // Place T. Rex on (TR02, TR03), Arthur (enemy) on TR01
    // Both TR02 (primary) AND TR03 (secondary) block Arthur!
    const state = placeFighters(base, {
      'f-0-hero': { primary: 'TR02', secondary: 'TR03', isLarge: true },
      'f-1-hero': 'TR01',
    });
    expect(isFreeEndpoint(state, 'f-1-hero', posOf(state, 'TR02'))).toBe(false);
    expect(isFreeEndpoint(state, 'f-1-hero', posOf(state, 'TR03'))).toBe(false);
    expect(isTraversable(state, 'f-1-hero', posOf(state, 'TR02'))).toBe(false);
    expect(isTraversable(state, 'f-1-hero', posOf(state, 'TR03'))).toBe(false);

    // Reach-2 from SECONDARY space: find a space at distance 2 from TR03 (and >2 from TR02 if possible)
    const reachFromSecondary = base.boardState.cells
      .flat()
      .filter((c) => c.spaceId)
      .find(
        (c) =>
          boardDistance(base.boardState, posOf(base, 'TR03'), c) === 2 &&
          boardDistance(base.boardState, posOf(base, 'TR02'), c) === 3,
      )!;
    expect(reachFromSecondary).toBeDefined();

    const reachState = placeFighters(base, {
      'f-0-hero': { primary: 'TR02', secondary: 'TR03', isLarge: true },
      'f-1-hero': reachFromSecondary.spaceId!,
    });
    const atkCard = reachState.handZones['seat-0'].cards[0].id;
    const reachAttack = await s03Engine().executor.executeAttack(
      { gameId: reachState.gameId, attackerId: 'f-0-hero', targetId: 'f-1-hero', cardId: atkCard } as AttackDto,
      ctx(reachState, 'seat-0'),
    );
    expect(reachAttack.success).toBe(true);

    // Maneuvering T. Rex from TR02 -> TR01 trails secondaryPosition to TR02!
    const moveState = placeFighters(base, {
      'f-0-hero': { primary: 'TR02', secondary: 'TR03', isLarge: true },
      'f-1-hero': 'TR26',
    });
    const mv = await runManeuver(moveState, 'f-0-hero', [posOf(base, 'TR01')]);
    expect(mv.success).toBe(true);
    const movedTrex = mv.gameState!.fighters.find((f) => f.id === 'f-0-hero')!;
    expect(movedTrex.position).toEqual(posOf(base, 'TR01'));
    expect(movedTrex.secondaryPosition).toEqual(posOf(base, 'TR02'));
  });
});

// ============================================================================
// Group 6 — Tales to Amaze Co-op Boards (`mcminnville-or`, `point-pleasant`)
// ============================================================================

describe('Group 6a — McMinnville OR (8 Alien Fields & UFO Threat Track)', () => {
  it('initializes 8 Alien Fields, detects multi-field borders, places/removes aliens, and advances UFO threat track', async () => {
    const base = await initOnBoard('mcminnville-or');
    expect(base.boardState.mechanics?.trayPreset).toBe('T2-LG');
    expect(base.boardState.mechanics?.alienFields).toHaveLength(8);
    expect(base.boardState.mechanicsState?.alienFields).toHaveLength(8);
    expect(base.boardState.mechanicsState?.coop?.active).toBe(true);

    // MC17 borders BOTH Field 4 and Field 6!
    const mc17Fields = getBorderingAlienFields(base.boardState, 'MC17').map((f) => f.id).sort();
    expect(mc17Fields).toEqual([4, 6]);

    // Place 2 aliens on Field 1, and overflow Field 2 past max (8) -> advances threat
    let state = placeAlienToken(base, 1, 2).state;
    expect(state.boardState.mechanicsState!.alienFields!.find((f) => f.id === 1)!.aliens).toBe(2);

    const overflow = placeAlienToken(state, 2, 10);
    expect(overflow.success).toBe(true);
    expect(overflow.field!.aliens).toBe(8);
    expect(overflow.threatAdvanced).toBe(2);
    state = overflow.state;
    expect(state.boardState.mechanicsState!.coop!.threat).toBe(2);

    // Removing alien from Field 1 fails when fighter is NOT bordering Field 1, succeeds on MC01
    const farState = placeFighters(state, { 'f-0-hero': 'MC39' });
    expect(removeAlienToken(farState, 1, 'f-0-hero').code).toBe('OUT_OF_RANGE');

    const borderState = placeFighters(state, { 'f-0-hero': 'MC01' });
    const removed = removeAlienToken(borderState, 1, 'f-0-hero');
    expect(removed.success).toBe(true);
    expect(removed.field!.aliens).toBe(1);

    // Advance UFO Threat Track: 2 active fields (Field 1 & Field 2) -> +3 threat (1 + 2 = 3), then push over 12 to trigger UFO event
    const adv1 = advanceUfoThreatTrack(removed.state);
    expect(adv1.success).toBe(true);
    expect(adv1.threat).toBe(5);
    expect(adv1.triggered).toBe(false);

    const advTrigger = advanceUfoThreatTrack(adv1.state, 8);
    expect(advTrigger.triggered).toBe(true);
    expect(advTrigger.state.boardState.mechanicsState!.coop!.threatTriggers).toBe(1);
  });
});

describe('Group 6b — Point Pleasant (4 Mothman Bridges, Doom + BOOST Discard, Bridge Destruction)', () => {
  it('intact bridges connect endpoints in co-op mode, discard removes BOOST Doom AND activates bridge effect, and destruction severs spans 1->2->3->4', async () => {
    const base = await initOnBoard('point-pleasant');
    expect(base.boardState.mechanics?.trayPreset).toBe('T2-LG');
    expect(base.boardState.mechanics?.bridges).toHaveLength(4);
    expect(base.boardState.mechanicsState?.bridges).toHaveLength(4);

    // Bridge 1 connects PP12 <-> PP13 while intact in co-op mode
    const p12 = posOf(base, 'PP12');
    const p13 = posOf(base, 'PP13');
    expect(isBridgeConnectionActive(base.boardState, p12, p13)).toBe(true);
    expect(isAdjacent(base.boardState, p12, p13)).toBe(true);

    // In competitive mode (coop.active = false), bridge does NOT act as an edge
    const compState: GameState = {
      ...base,
      boardState: {
        ...base.boardState,
        mechanicsState: {
          ...base.boardState.mechanicsState!,
          coop: { ...base.boardState.mechanicsState!.coop!, active: false },
        },
      },
    };
    expect(isBridgeConnectionActive(compState.boardState, p12, p13)).toBe(false);
    expect(isAdjacent(compState.boardState, p12, p13)).toBe(false);

    // Add 5 Doom to Bridge 1 (Covered Bridge)
    let state = addBridgeDoom(base, 1, 5).state;
    expect(state.boardState.mechanicsState!.bridges!.find((b) => b.id === 1)!.doom).toBe(5);

    // Wounded fighter standing on PP12 discards a BOOST-3 card at Bridge 1:
    // MUST BOTH remove 3 Doom (5 -> 2) AND activate Covered Bridge effect (heal +1: 12 -> 13)!
    const boost3Card: Card = {
      id: 'pp-boost3',
      cardId: 'pp-boost3',
      name: 'Heroic Resolve',
      nameEn: 'Heroic Resolve',
      nameRu: 'Решимость',
      cardType: CardType.VERSATILE,
      attackValue: 3,
      defenseValue: 3,
      boostValue: 3,
    };
    const atBridge: GameState = {
      ...placeFighters(state, { 'f-0-hero': 'PP12', 'f-1-hero': 'PP41' }),
      fighters: placeFighters(state, { 'f-0-hero': 'PP12', 'f-1-hero': 'PP41' }).fighters.map((f) =>
        f.id === 'f-0-hero' ? { ...f, health: 12 } : f,
      ),
      handZones: {
        ...state.handZones,
        'seat-0': { cards: [{ ...boost3Card, isVisible: false }], maxSize: 7 },
      },
    };

    const discarded = discardCardAtBridge(atBridge, 'seat-0', 'f-0-hero', 1, 'pp-boost3', {
      activateBridgeEffect: true,
    });
    expect(discarded.success).toBe(true);
    expect(discarded.doomRemoved).toBe(3);
    expect(discarded.bridgeEffectActivated).toBe(true);
    expect(discarded.bridge!.doom).toBe(2);
    expect(discarded.state.fighters.find((f) => f.id === 'f-0-hero')!.health).toBe(13);
    expect(discarded.state.handZones['seat-0'].cards).toHaveLength(0);
    expect(discarded.state.discardPiles['seat-0'].some((c) => c.id === 'pp-boost3')).toBe(true);

    // Optional activateBridgeEffect: false removes BOOST Doom without activating bridge effect
    const atBridge2: GameState = {
      ...discarded.state,
      handZones: {
        ...discarded.state.handZones,
        'seat-0': { cards: [{ ...boost3Card, id: 'pp-boost3b', isVisible: false }], maxSize: 7 },
      },
    };
    const noFx = discardCardAtBridge(atBridge2, 'seat-0', 'f-0-hero', 1, 'pp-boost3b', {
      activateBridgeEffect: false,
    });
    expect(noFx.success).toBe(true);
    expect(noFx.doomRemoved).toBe(2);
    expect(noFx.bridgeEffectActivated).toBe(false);
    expect(noFx.state.fighters.find((f) => f.id === 'f-0-hero')!.health).toBe(13);

    // Bridge destruction at Doom threshold (8) severs Bridge 1 connection PP12 <-> PP13!
    const doomDestroy = addBridgeDoom(noFx.state, 1, 8);
    expect(doomDestroy.success).toBe(true);
    expect(doomDestroy.bridgeDestroyed).toBe(true);
    expect(isBridgeConnectionActive(doomDestroy.state.boardState, p12, p13)).toBe(false);
    expect(isAdjacent(doomDestroy.state.boardState, p12, p13)).toBe(false);
    expect(getLowestIntactBridge(doomDestroy.state.boardState)?.id).toBe(2);

    // Threat track destroys remaining bridges in strict order 2 -> 3 -> 4 and sets coopLoss!
    let tState = doomDestroy.state;
    for (const expectedDestroyed of [2, 3, 4]) {
      const adv = advanceMothmanThreatTrack(tState, 12);
      expect(adv.success).toBe(true);
      expect(adv.destroyedBridgeId).toBe(expectedDestroyed);
      tState = adv.state;
    }
    expect(areAllBridgesDestroyed(tState)).toBe(true);
    expect(tState.boardState.mechanicsState!.coop!.coopLoss).toBe(true);
  });
});
