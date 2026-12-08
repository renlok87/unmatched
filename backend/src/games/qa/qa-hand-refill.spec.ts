import { ForbiddenException } from '@nestjs/common';
import {
  CardType,
  EffectTiming,
  EffectType,
  FighterType,
  GamePhase,
  createEmptyBoardState,
  type Card,
  type GameState,
} from '../../game-engine/models';
import { isQaMenuEnabled, type QaMatchConfig } from '../../game-engine/models/qa-config.model';
import {
  applyQaAutoRefill,
  applyQaStatePreset,
  arrangeInitialDeckForQa,
  recordQaMechanicTrace,
  selectQaDrawCards,
} from '../../game-engine/services/qa-hand-refill.helper';
import { DeckManagementService } from '../../game-engine/services/deck-management.service';
import { serializeGameState, deserializeGameState } from '../state/game-state-serialization';
import { filterPrivateGameState } from '../state/game-state-projection';
import { QaEnabledGuard } from './qa-enabled.guard';

function makeCard(cardId: string, copy: number, cardType: CardType, name = cardId): Card {
  return {
    id: `${cardId}::${copy}`,
    cardId,
    name,
    nameEn: name,
    nameRu: name,
    cardType,
    attackValue: cardType === CardType.ATTACK || cardType === CardType.VERSATILE ? 3 : undefined,
    defenseValue: cardType === CardType.DEFENSE || cardType === CardType.VERSATILE ? 3 : undefined,
    boostValue: 2,
    effects: [
      {
        id: `${cardId}-eff-0`,
        type: EffectType.DRAW_CARD,
        timing: EffectTiming.AFTER_COMBAT,
        value: 1,
        when: { kind: 'WON_COMBAT' },
      },
    ],
  };
}

function makeDeck(): Card[] {
  return [
    makeCard('atk-1', 0, CardType.ATTACK, 'Strike A'),
    makeCard('atk-1', 1, CardType.ATTACK, 'Strike A'),
    makeCard('atk-2', 0, CardType.ATTACK, 'Strike B'),
    makeCard('def-1', 0, CardType.DEFENSE, 'Shield A'),
    makeCard('def-1', 1, CardType.DEFENSE, 'Shield A'),
    makeCard('ver-1', 0, CardType.VERSATILE, 'Feint'),
    makeCard('ver-2', 0, CardType.VERSATILE, 'Regroup'),
    makeCard('sch-1', 0, CardType.SCHEME, 'Plot A'),
    makeCard('sch-2', 0, CardType.SCHEME, 'Plot B'),
  ];
}

function makeState(qaConfig?: QaMatchConfig): GameState {
  const board = createEmptyBoardState(6, 6);
  const deck = makeDeck();
  return {
    gameId: 'qa-test-game',
    sequenceNumber: 1,
    phase: GamePhase.ACTION_MANEUVER,
    turnCount: 1,
    currentTurnPlayerId: 'u-host',
    players: [
      { userId: 'u-host', heroId: 'h-beo', health: 17, maxHealth: 17, fighterIds: ['f-0-hero', 'f-0-sk1'], isAlive: true },
      { userId: 'u-joiner', heroId: 'h-med', health: 16, maxHealth: 16, fighterIds: ['f-1-hero', 'f-1-sk1'], isAlive: true },
    ],
    fighters: [
      {
        id: 'f-0-hero', ownerId: 'u-host', heroId: 'h-beo', heroSlug: 'beowulf', name: 'Beowulf',
        type: FighterType.HERO, health: 17, maxHealth: 17, position: { x: 1, y: 1 },
        effects: [{ type: 'rage', value: 1, duration: 'permanent', source: 'beowulf' }],
        hasSidekick: true, sidekickIds: ['f-0-sk1'], movement: 2, attackType: 'melee',
      },
      {
        id: 'f-0-sk1', ownerId: 'u-host', heroId: 'h-beo', heroSlug: 'beowulf', name: 'Wiglaf',
        type: FighterType.MINION, health: 9, maxHealth: 9, position: { x: 1, y: 2 },
        effects: [], hasSidekick: false, movement: 2, attackType: 'melee',
      },
      {
        id: 'f-1-hero', ownerId: 'u-joiner', heroId: 'h-med', heroSlug: 'medusa', name: 'Medusa',
        type: FighterType.HERO, health: 16, maxHealth: 16, position: { x: 4, y: 4 },
        effects: [], hasSidekick: true, sidekickIds: ['f-1-sk1'], movement: 3, attackType: 'ranged',
      },
      {
        id: 'f-1-sk1', ownerId: 'u-joiner', heroId: 'h-med', heroSlug: 'medusa', name: 'Harpy 1',
        type: FighterType.MINION, health: 1, maxHealth: 1, position: { x: 4, y: 5 },
        effects: [], hasSidekick: false, movement: 3, attackType: 'melee',
      },
    ],
    decks: {
      'u-host': { cards: deck, drawPile: deck.slice(2), topCard: deck[2] },
      'u-joiner': { cards: deck, drawPile: deck.slice(2), topCard: deck[2] },
    },
    discardPiles: { 'u-host': [], 'u-joiner': [] },
    handZones: {
      'u-host': { cards: deck.slice(0, 2).map((c) => ({ ...c, isVisible: true })), maxSize: 7 },
      'u-joiner': { cards: deck.slice(0, 2).map((c) => ({ ...c, isVisible: true })), maxSize: 7 },
    },
    boardState: board,
    metadata: {
      lastActionAt: new Date('2026-12-08T00:00:00Z'),
      lastActionBy: 'system',
      version: 1,
      actionsRemaining: 2,
      ...(qaConfig ? { qaConfig } : {}),
    },
  };
}

describe('QA Match Lab: deterministic hand refill, presets, guard & mechanic trace', () => {
  const prevFlag = process.env.UNMATCHED_QA_MENU_ENABLED;

  afterEach(() => {
    if (prevFlag === undefined) delete process.env.UNMATCHED_QA_MENU_ENABLED;
    else process.env.UNMATCHED_QA_MENU_ENABLED = prevFlag;
  });

  it('strictly gates QA endpoints behind UNMATCHED_QA_MENU_ENABLED', () => {
    delete process.env.UNMATCHED_QA_MENU_ENABLED;
    expect(isQaMenuEnabled()).toBe(false);
    const guard = new QaEnabledGuard();
    expect(() => guard.canActivate({} as any)).toThrow(ForbiddenException);

    process.env.UNMATCHED_QA_MENU_ENABLED = '1';
    expect(isQaMenuEnabled()).toBe(true);
    expect(guard.canActivate({} as any)).toBe(true);
  });

  it('CYCLE_ALL_UNIQUE deals every unique catalog card interleaved before any duplicate', () => {
    const deck = makeDeck();
    const res = arrangeInitialDeckForQa(deck, { policy: 'CYCLE_ALL_UNIQUE' }, 5)!;
    expect(res).not.toBeNull();
    expect(res.hand.map((c) => c.cardId)).toEqual(['atk-1', 'def-1', 'ver-1', 'sch-1', 'atk-2']);
    // Next 2 cards in drawPile must be remaining unique cards (ver-2, sch-2) before duplicate copies
    expect(res.drawPile.slice(0, 2).map((c) => c.cardId)).toEqual(['ver-2', 'sch-2']);
    expect(res.updatedConfig?.seenCatalogIds).toEqual(['atk-1', 'def-1', 'ver-1', 'sch-1', 'atk-2']);
  });

  it('SCRIPTED_REFILL_QUEUE delivers exact starting hand, deterministic draws, recycling, and exhaustion', async () => {
    const deck = makeDeck();
    const queue = ['sch-2', 'def-1', 'ver-2', 'atk-2', 'sch-1', 'ver-1'];
    const arranged = arrangeInitialDeckForQa(
      deck,
      { policy: 'SCRIPTED_REFILL_QUEUE', refillQueue: queue, loopQueue: true, recycleFromDiscard: true },
      3,
    )!;
    expect(arranged.hand.map((c) => c.cardId)).toEqual(['sch-2', 'def-1', 'ver-2']);
    expect(arranged.updatedConfig?.cursor).toBe(3);

    const state = makeState({
      enabled: true,
      recordTrace: true,
      players: {
        'u-host': {
          policy: 'SCRIPTED_REFILL_QUEUE',
          refillQueue: ['ver-2', 'sch-1', 'atk-1'],
          cursor: 0,
          loopQueue: true,
          recycleFromDiscard: true,
        },
      },
    });
    const deckSvc = new DeckManagementService();
    const after1 = await deckSvc.drawCards(state, 'u-host', 2);
    const drawnIds = after1.handZones['u-host'].cards.slice(-2).map((c) => c.cardId);
    expect(drawnIds).toEqual(['ver-2', 'sch-1']);
    expect(after1.metadata.qaConfig?.players?.['u-host']?.cursor).toBe(2);

    // Next draw asks for 'atk-1', which is already in hand/not in drawPile -> recycles safely
    const emptyPileState: GameState = {
      ...after1,
      decks: {
        ...after1.decks,
        'u-host': { ...after1.decks['u-host'], drawPile: [], topCard: undefined },
      },
    };
    const afterRecycle = await deckSvc.drawCards(emptyPileState, 'u-host', 1);
    expect(afterRecycle.handZones['u-host'].cards.at(-1)?.cardId).toBe('atk-1');
    expect(afterRecycle.fighters.find((f) => f.id === 'f-0-hero')?.health).toBe(17);

    // With allowExhaustion: true and empty drawPile -> honest exhaustion damage (-2 HP)
    const exhaustState: GameState = {
      ...emptyPileState,
      metadata: {
        ...emptyPileState.metadata,
        qaConfig: {
          enabled: true,
          players: {
            'u-host': {
              policy: 'SCRIPTED_REFILL_QUEUE',
              refillQueue: ['atk-1'],
              cursor: 0,
              allowExhaustion: true,
              recycleFromDiscard: false,
            },
          },
        },
      },
    };
    const afterExhaust = await deckSvc.drawCards(exhaustState, 'u-host', 1);
    expect(afterExhaust.fighters.find((f) => f.id === 'f-0-hero')?.health).toBe(15);
  });

  it('autoRefillToSize tops up hand cleanly without exhaustion damage', () => {
    const state = makeState({
      enabled: true,
      players: {
        'u-host': {
          policy: 'SCRIPTED_REFILL_QUEUE',
          refillQueue: ['ver-2', 'sch-1', 'def-1'],
          cursor: 0,
          autoRefillToSize: 5,
        },
      },
    });
    expect(state.handZones['u-host'].cards.length).toBe(2);
    const refilled = applyQaAutoRefill(state, 'u-host');
    expect(refilled.handZones['u-host'].cards.length).toBe(5);
    expect(refilled.handZones['u-host'].cards.slice(2).map((c) => c.cardId)).toEqual(['ver-2', 'sch-1', 'def-1']);
  });

  it('applyQaStatePreset applies adjacency, flank, sidekick adjacency, fog, rage, HP, drawPileSize, and handSize', () => {
    const base = makeState({ enabled: true });
    const out = applyQaStatePreset(
      base,
      {
        adjacentStart: true,
        flankJoiner: true,
        targetSidekickAdjacent: true,
        fogOnHostStart: true,
        hostHp: 5,
        joinerHp: 9,
        hostRage: 3,
        hostDrawPileSize: 0,
        hostStartingHandSize: 1,
        joinerStartingHandSize: 5,
      },
      'u-host',
      'u-joiner',
    );
    const hostHero = out.fighters.find((f) => f.id === 'f-0-hero')!;
    const joinerHero = out.fighters.find((f) => f.id === 'f-1-hero')!;
    const hostSk = out.fighters.find((f) => f.id === 'f-0-sk1')!;
    const joinerSk = out.fighters.find((f) => f.id === 'f-1-sk1')!;
    const manhattan = (a: { x: number; y: number }, b: { x: number; y: number }) =>
      Math.abs(a.x - b.x) + Math.abs(a.y - b.y);

    expect(hostHero.health).toBe(5);
    expect(joinerHero.health).toBe(9);
    expect(hostHero.effects.find((e) => e.type === 'rage')?.value).toBe(3);
    expect(manhattan(hostHero.position, joinerHero.position)).toBe(1);
    expect(manhattan(hostHero.position, joinerSk.position)).toBe(1);
    expect(manhattan(hostSk.position, joinerHero.position)).toBe(1);
    expect(out.boardState.fog[`${hostHero.position.x}:${hostHero.position.y}`]).toBe(true);
    expect(out.metadata.startedOnFog).toBe(true);
    expect(out.decks['u-host'].drawPile.length).toBe(0);
    expect(out.handZones['u-host'].cards.length).toBe(1);
    expect(out.handZones['u-joiner'].cards.length).toBe(5);
  });

  it('records qaTrace, round-trips through serialization, and strips QA internals from filterPrivateGameState', () => {
    const before = makeState({ enabled: true, recordTrace: true, scenarioId: 'TEST-TRACE' });
    const after: GameState = {
      ...before,
      sequenceNumber: 2,
      fighters: before.fighters.map((f) => (f.id === 'f-1-hero' ? { ...f, health: 13 } : f)),
      discardPiles: { ...before.discardPiles, 'u-host': [before.handZones['u-host'].cards[0]] },
    };
    const traced = recordQaMechanicTrace(before, after, 'playScheme', 'u-host', {
      appliedEffects: [
        {
          effectId: 'atk-1-eff-0',
          success: true,
          targetIds: ['f-1-hero'],
          valueApplied: 3,
          source: {
            playerId: 'u-host',
            cardId: 'atk-1::0',
            catalogId: 'atk-1',
            cardName: 'Strike A',
            kind: EffectType.DAMAGE,
          },
        },
      ],
    });
    expect(traced.metadata.qaTrace?.length).toBe(1);
    expect(traced.metadata.qaTrace?.[0].hpDeltas['f-1-hero']).toBe(-3);
    expect(traced.metadata.qaTrace?.[0].effects[0].whenKind).toBe('WON_COMBAT');

    const roundTrip = deserializeGameState(serializeGameState(traced));
    expect(roundTrip.metadata.qaConfig?.scenarioId).toBe('TEST-TRACE');
    expect(roundTrip.metadata.qaTrace?.length).toBe(1);

    const projected = filterPrivateGameState(roundTrip, 'u-host');
    expect(projected.metadata.qaConfig).toBeUndefined();
    expect(projected.metadata.qaTrace).toBeUndefined();
    expect(projected.metadata.qaStepEffects).toBeUndefined();
    expect(selectQaDrawCards(makeState(), 'u-host', 1)).toBeNull();
  });

  it('drains qaStepEffects, maps Russian no-targets to NO_TARGETS, and traces ALLOW_BASKET_DEFENSE / HOUDINI passives', () => {
    const before = makeState({ enabled: true, recordTrace: true, scenarioId: 'TEST-PASSIVES' });
    const basketCard: Card = {
      id: 'basket-def::0',
      cardId: 'basket-def',
      name: 'What Big Ears You Have',
      nameEn: 'What Big Ears You Have',
      nameRu: 'Какие большие у тебя уши',
      cardType: CardType.ATTACK,
      attackValue: 4,
      boostValue: 2,
      effects: [{ id: 'basket-eff-0', type: EffectType.ALLOW_BASKET_DEFENSE, timing: EffectTiming.ON_PLAY }],
    };
    const after: GameState = {
      ...before,
      sequenceNumber: 3,
      discardPiles: { ...before.discardPiles, 'u-host': [basketCard] },
      metadata: {
        ...before.metadata,
        combatInfo: {
          attackerId: 'f-1-hero',
          defenderId: 'u-host',
          targetFighterId: 'f-0-hero',
          attackerCardId: 'opp-atk',
          defenderCardId: 'basket-def::0',
          attackValue: 3,
          defenseValue: 4,
          startedAt: new Date(),
        },
        qaStepEffects: [
          {
            effectId: 'boost-eff-1',
            catalogId: 'houdini-1',
            cardName: 'And the Beautiful Bess!',
            type: EffectType.GAIN_ACTION,
            timing: EffectTiming.ON_BOOST,
            whenKind: 'IS_OWN_TURN',
            outcome: 'APPLIED',
            targets: ['u-host'],
          },
        ],
      },
    };
    const traced = recordQaMechanicTrace(before, after, 'playDefense', 'u-host', {
      appliedEffects: [
        {
          effectId: 'voyage-home-after-1',
          success: false,
          targetIds: [],
          message: 'Подходящих карт в сбросе нет',
        },
      ],
    });
    expect(traced.metadata.qaStepEffects).toBeUndefined();
    const effs = traced.metadata.qaTrace?.[0].effects ?? [];
    expect(effs.some((e) => e.type === EffectType.GAIN_ACTION && e.whenKind === 'IS_OWN_TURN')).toBe(true);
    expect(effs.some((e) => e.type === EffectType.ALLOW_BASKET_DEFENSE && e.outcome === 'APPLIED')).toBe(true);
    expect(effs.find((e) => e.effectId === 'voyage-home-after-1')?.outcome).toBe('NO_TARGETS');
  });
});
