import { describe, expect, it } from 'vitest';
import type { GameCard, GameState } from '../../types/graphql';
import { cardLabel, diffState, extractHandCards, posStr, resolveCardRef, resolveFighterRef, summarizeState } from './stateFormat';
import type { PlayerSlotsState } from './types';

const slots: PlayerSlotsState = {
  P1: { key: 'P1', token: 't1', userId: 'u1', username: 'admin' },
  P2: { key: 'P2', token: 't2', userId: 'u2', username: 'tester2' },
};

const baseState: GameState = {
  gameId: 'g1',
  sequenceNumber: 3,
  phase: 'ACTION_MANEUVER',
  turnCount: 2,
  currentTurnPlayerId: 'u1',
  players: [
    { userId: 'u1', heroId: 'h1', health: 16, maxHealth: 16, fighterIds: ['f-medusa'], isAlive: true },
    { userId: 'u2', heroId: 'h2', health: 18, maxHealth: 18, fighterIds: ['f-arthur'], isAlive: true },
  ],
  fighters: [
    {
      id: 'f-medusa',
      ownerId: 'u1',
      heroId: 'h1',
      name: 'Medusa',
      type: 'HERO',
      health: 16,
      maxHealth: 16,
      position: { x: 1, y: 2 },
      attackType: 'ranged',
      effects: [],
    },
    {
      id: 'f-arthur',
      ownerId: 'u2',
      heroId: 'h2',
      name: 'King Arthur',
      type: 'HERO',
      health: 18,
      maxHealth: 18,
      position: { x: 4, y: 5 },
      attackType: 'melee',
      effects: [{ type: 'boosted' }],
    },
  ],
  metadata: { actionsRemaining: 2 },
};

const hand: GameCard[] = [
  { id: 'card-feint-1', name: 'Feint', cardType: 'VERSATILE', attackValue: 2, defenseValue: 2, boostValue: 1 },
  { id: 'card-gaze-2', name: 'Gaze of Stone', cardType: 'ATTACK', attackValue: 2, boostValue: 4 },
];

describe('game-tester stateFormat (ROAD-04)', () => {
  it('formats positions, cards, and full state summary without loose typing', () => {
    expect(posStr({ x: 3, y: 7 })).toBe('(3,7)');
    expect(posStr('{"x":2,"y":1}')).toBe('(2,1)');
    expect(posStr(undefined)).toBe('(?)');
    expect(cardLabel(hand[0], 0)).toBe('c0 [VERSATILE] Feint ⚔2 🛡2 ⬆1');

    const text = summarizeState(baseState, slots, { P1: hand, P2: [] });
    expect(text).toContain('Ход 2 | фаза ACTION_MANEUVER | ходит P1:admin | действий: 2 | seq 3');
    expect(text).toContain('f0 Medusa (HERO) 🏹 HP 16/16 @ (1,2) — P1:admin');
    expect(text).toContain('f1 King Arthur (HERO) 🗡 HP 18/18 @ (4,5) — P2:tester2 fx:boosted');
  });

  it('computes state diffs for phase, HP, and movement', () => {
    const nextState: GameState = {
      ...baseState,
      phase: 'COMBAT',
      fighters: [
        baseState.fighters[0]!,
        { ...baseState.fighters[1]!, health: 14, position: { x: 3, y: 5 } },
      ],
      metadata: { actionsRemaining: 1 },
    };
    const delta = diffState(baseState, nextState, slots);
    expect(delta).toContain('фаза ACTION_MANEUVER → COMBAT');
    expect(delta).toContain('действия 2 → 1');
    expect(delta).toContain('💥 King Arthur HP 18 → 14');
    expect(delta).toContain('📍 King Arthur (4,5) → (3,5)');
  });

  it('resolves fighters, cards, and serialized hand zones cleanly', () => {
    expect(resolveFighterRef(baseState.fighters, 'f0').id).toBe('f-medusa');
    expect(resolveFighterRef(baseState.fighters, 'king arthur').id).toBe('f-arthur');
    expect(resolveCardRef(hand, 'P1', 'c1').id).toBe('card-gaze-2');
    expect(resolveCardRef(hand, 'P1', 'card-feint').id).toBe('card-feint-1');
    expect(extractHandCards({ cards: JSON.stringify(hand) })).toHaveLength(2);
  });
});
