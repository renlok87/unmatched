/**
 * Regression tests for Wave 1 backend fixes discovered during the 36x36 real-UI UE5 tournament
 * (UIBUG-001, UIBUG-002, UIBUG-004, UIBUG-006, UIBUG-007, UIBUG-008, UIBUG-014, UIBUG-017).
 */
import { isTraversable } from '../movement/traversal';
import { handleHeroSpecificEffect } from '../effects/handlers/hero-specific.handler';
import { resolveRevealedCardChoice } from './action-handlers/pending-card-choices.handler';
import { filterPrivateGameState } from '../../games/state/game-state-projection';
import { fogPending } from '../engine/invisible-man';
import { yennengaDamagePending, validArcherDamage } from '../engine/yennenga';
import { CardType, EffectTarget, EffectTiming, EffectType, FighterType, GamePhase, type GameState } from '../models';
import { GameRulesValidator } from '../validators/game-rules.validator';
import { AdjacencyService } from '../engine/adjacency.service';

const baseMeta = {
  lastActionAt: new Date(),
  lastActionBy: 'p1',
  version: 1,
  actionsRemaining: 2,
  rngSeed: 12345,
};

function makeBaseState(overrides: Partial<GameState> = {}): GameState {
  return {
    gameId: 'test-game',
    phase: GamePhase.ACTION_MANEUVER,
    sequenceNumber: 10,
    turnCount: 3,
    currentTurnPlayerId: 'p1',
    players: [
      { userId: 'p1', username: 'P1', heroId: 'beowulf', isAlive: true, seatOrder: 0 },
      { userId: 'p2', username: 'P2', heroId: 'titania', isAlive: true, seatOrder: 1 },
    ],
    fighters: [
      {
        id: 'f-p1-hero',
        ownerId: 'p1',
        name: 'Beowulf',
        heroId: 'beowulf',
        heroSlug: 'beowulf',
        type: FighterType.HERO,
        hasSidekick: false,
        health: 17,
        maxHealth: 17,
        movement: 2,
        position: { x: 0, y: 0 },
        isDefeated: false,
        effects: [],
      },
      {
        id: 'f-p2-hero',
        ownerId: 'p2',
        name: 'Titania',
        heroId: 'titania',
        heroSlug: 'titania',
        type: FighterType.HERO,
        hasSidekick: false,
        health: 12,
        maxHealth: 12,
        movement: 2,
        position: { x: 1, y: 0 },
        isDefeated: false,
        effects: [],
      },
    ],
    boardState: {
      width: 3,
      height: 1,
      cells: [[
        { type: 'normal', x: 0, y: 0, zones: ['z1'] },
        { type: 'normal', x: 1, y: 0, zones: ['z1'] },
        { type: 'normal', x: 2, y: 0, zones: ['z1'] },
      ]],
    },
    handZones: {
      p1: { cards: [], maxSize: 7 },
      p2: { cards: [], maxSize: 7 },
    },
    decks: {
      p1: { cards: [], drawPile: [], discardPile: [] },
      p2: { cards: [], drawPile: [], discardPile: [] },
    },
    discardPiles: { p1: [], p2: [] },
    metadata: { ...baseMeta },
    ...overrides,
  } as GameState;
}

describe('UI Tournament Wave 1 Backend Regression Fixes', () => {
  it('UIBUG-001: RAGE_FROM_OPPONENT_DISCARD safely no-ops when opponent hand is empty', async () => {
    const state = makeBaseState({
      handZones: { p1: { cards: [], maxSize: 7 }, p2: { cards: [], maxSize: 7 } },
    });
    const discardRandomCard = jest.fn(() => {
      throw new Error('Should not be called on empty hand');
    });
    const outcome = await handleHeroSpecificEffect({
      state,
      effect: { id: 'e1', type: EffectType.RAGE_FROM_OPPONENT_DISCARD, timing: EffectTiming.ON_PLAY, target: EffectTarget.OPPONENT_PLAYER },
      context: { playerId: 'p1', card: { id: 'scheme::0', cardId: 'scheme', name: 'Scheme', nameEn: 'Scheme', nameRu: 'Схема', cardType: CardType.SCHEME } },
      deps: { deckManagement: { discardRandomCard } } as any,
      value: 0,
      ok: (partial) => ({ success: true, effectId: 'e1', targetIds: [], ...partial }),
      noTargets: () => ({ state, result: { success: false, effectId: 'e1', targetIds: [] } }),
      applySubEffect: async (s) => ({ state: s, result: { success: true, effectId: 'e1', targetIds: [] } }),
      applySubEffectPruned: async (s) => ({ state: s, result: { success: true, effectId: 'e1', targetIds: [] } }),
    });
    expect(outcome).not.toBeNull();
    expect(outcome!.result.success).toBe(false);
    expect(discardRandomCard).not.toHaveBeenCalled();
  });

  it('UIBUG-002: isTraversable allows Titania with glamour-invisibility to move through opposing fighters', () => {
    const blockedState = makeBaseState();
    expect(isTraversable(blockedState, 'f-p2-hero', { x: 0, y: 0 })).toBe(false);

    const invisibleState = makeBaseState({
      fighters: blockedState.fighters.map((f) =>
        f.id === 'f-p2-hero'
          ? { ...f, effects: [{ type: 'glamour-invisibility', duration: 'permanent', source: 'titania-glamour' }] }
          : f,
      ),
    });
    expect(isTraversable(invisibleState, 'f-p2-hero', { x: 0, y: 0 })).toBe(true);
    expect(isTraversable(invisibleState, 'f-p1-hero', { x: 1, y: 0 })).toBe(false);
  });

  it('UIBUG-004: REPLACE_OWN_ATTACK accepts ANY-banner attack/versatile cards', async () => {
    const rulesValidator = new GameRulesValidator(new AdjacencyService());
    const originalCard = {
      id: 'sleight::0',
      cardId: 'sleight',
      name: 'Sleight of Hand',
      nameEn: 'Sleight of Hand',
      nameRu: 'Ловкость рук',
      cardType: CardType.ATTACK,
      attackValue: 1,
      bannerName: 'ANY',
      isVisible: true,
    };
    const anyCard = {
      id: 'spectacle::0',
      cardId: 'spectacle',
      name: 'The Show',
      nameEn: 'The Show',
      nameRu: 'Зрелище',
      cardType: CardType.ATTACK,
      attackValue: 3,
      bannerName: 'ANY',
      isVisible: true,
    };
    const state = makeBaseState({
      phase: GamePhase.COMBAT_RESOLVE,
      fighters: [
        {
          id: 'f-houdini',
          ownerId: 'p1',
          name: 'Harry Houdini',
          heroId: 'harry-houdini',
          heroSlug: 'harry-houdini',
          type: FighterType.HERO,
          hasSidekick: false,
          health: 14,
          maxHealth: 14,
          movement: 2,
          position: { x: 0, y: 0 },
          isDefeated: false,
          effects: [],
        },
        {
          id: 'f-dracula',
          ownerId: 'p2',
          name: 'Dracula',
          heroId: 'dracula',
          heroSlug: 'dracula',
          type: FighterType.HERO,
          hasSidekick: false,
          health: 13,
          maxHealth: 13,
          movement: 2,
          position: { x: 1, y: 0 },
          isDefeated: false,
          effects: [],
        },
      ],
      handZones: {
        p1: { cards: [anyCard], maxSize: 7 },
        p2: { cards: [], maxSize: 7 },
      },
      discardPiles: {
        p1: [originalCard],
        p2: [],
      },
      metadata: {
        ...baseMeta,
        combatInfo: {
          attackerId: 'f-houdini',
          defenderId: 'p2',
          targetFighterId: 'f-dracula',
          attackerCardId: originalCard.id,
          attackValue: 1,
          defenseValue: 0,
          startedAt: new Date(),
        },
        combatEffectContinuation: { stage: 'ON_REVEAL' } as any,
      },
    });
    const pending = {
      id: 'replace-own-p0',
      type: 'REVEALED_CARD_CHOICE' as const,
      cardChoice: 'REPLACE_OWN_ATTACK' as const,
      playerId: 'p1',
      cardOwnerId: 'p1',
      value: 1,
      revealedCards: [anyCard],
      selectableCardIds: [anyCard.id],
    };
    const deps = {
      rulesValidator,
      deckManagement: {
        discardCard: jest.fn(async (s: GameState, uid: string, cid: string) => {
          const c = s.handZones[uid].cards.find((x) => x.id === cid)!;
          return {
            ...s,
            handZones: { ...s.handZones, [uid]: { ...s.handZones[uid], cards: s.handZones[uid].cards.filter((x) => x.id !== cid) } },
            discardPiles: { ...s.discardPiles, [uid]: [...(s.discardPiles[uid] ?? []), c] },
          };
        }),
      },
      cardEffectExecutor: {
        rebuildAttackReveal: jest.fn((s: GameState) => s),
      },
    } as any;
    const lifecycle = {
      drainAfterChoice: jest.fn(async (s: GameState) => s),
    } as any;

    const res = await resolveRevealedCardChoice(
      pending,
      [anyCard.id],
      { gameId: 'test-game', userId: 'p1', currentState: state },
      deps,
      lifecycle,
    );
    expect(res.success).toBe(true);
    expect(res.gameState?.metadata.combatInfo?.attackerCardId).toBe(anyCard.id);
    expect(res.gameState?.handZones.p1.cards.some((c) => c.id === originalCard.id)).toBe(true);
  });

  it('UIBUG-008 + UIBUG-014: filterPrivateGameState exposes attackFaceUp and includes bridge/item move bonus', () => {
    const atkCard = {
      id: 'witness::0',
      cardId: 'witness',
      name: 'Witness My Last Battle',
      nameEn: 'Witness My Last Battle',
      nameRu: 'Узрите мой последний бой',
      cardType: CardType.ATTACK,
      attackValue: 7,
      isVisible: true,
    };
    const state = makeBaseState({
      phase: GamePhase.COMBAT,
      fighters: [
        {
          id: 'f-p1-hero',
          ownerId: 'p1',
          name: 'Tomoe Gozen',
          heroId: 'tomoe-gozen',
          heroSlug: 'tomoe-gozen',
          type: FighterType.HERO,
          hasSidekick: false,
          health: 14,
          maxHealth: 14,
          movement: 2,
          position: { x: 0, y: 0 },
          isDefeated: false,
          effects: [{ type: 'bridgeMoveBonus', value: 1, duration: 'turn' }],
        },
        {
          id: 'f-p2-hero',
          ownerId: 'p2',
          name: 'Medusa',
          heroId: 'medusa',
          heroSlug: 'medusa',
          type: FighterType.HERO,
          hasSidekick: false,
          health: 16,
          maxHealth: 16,
          movement: 3,
          position: { x: 1, y: 0 },
          isDefeated: false,
          effects: [],
        },
      ],
      discardPiles: { p1: [atkCard], p2: [] },
      metadata: {
        ...baseMeta,
        pendingManeuver: { id: 'm1', playerId: 'p1' },
        combatInfo: {
          attackerId: 'f-p1-hero',
          defenderId: 'p2',
          targetFighterId: 'f-p2-hero',
          attackerCardId: atkCard.id,
          attackValue: 7,
          defenseValue: 0,
          attackFaceUp: true,
          startedAt: new Date(),
        },
      },
    });

    const p2View = filterPrivateGameState(state, 'p2');
    expect(p2View.metadata.combatInfo?.attackFaceUp).toBe(true);
    expect(p2View.metadata.combatInfo?.attackerCardId).toBe(atkCard.id);
    expect(p2View.metadata.combatInfo?.attackValue).toBe(7);
    expect(p2View.discardPiles.p1[0].id).toBe(atkCard.id);

    const p1View = filterPrivateGameState(state, 'p1');
    const p1Hero = p1View.fighters.find((f) => f.id === 'f-p1-hero')!;
    expect(p1Hero.movement).toBe(3);
  });

  it('UIBUG-017: fogPending localizes Ancient Leshen return prompt without English fighter name leak', () => {
    const state = makeBaseState({
      fighters: [
        {
          id: 'f-leshen',
          ownerId: 'p1',
          name: 'Ancient Leshen',
          heroId: 'ancient-leshen',
          heroSlug: 'ancient-leshen',
          type: FighterType.HERO,
          hasSidekick: false,
          health: 13,
          maxHealth: 13,
          movement: 2,
          position: { x: -1, y: -1 },
          isDefeated: false,
          effects: [],
        },
      ],
    });
    const pending = fogPending(state, 'fog-return:f-leshen:10', 'p1', { mode: 'return', fighterId: 'f-leshen' });
    expect(pending?.text).toBe('Верните Древнего лешего на свободную клетку');
  });

  it('UIBUG-007: validArcherDamage detects stale over-allocation cleanly', () => {
    const state = makeBaseState({
      fighters: [
        {
          id: 'f-yen',
          ownerId: 'p1',
          name: 'Yennenga',
          heroId: 'yennenga',
          heroSlug: 'yennenga',
          type: FighterType.HERO,
          hasSidekick: true,
          health: 15,
          maxHealth: 15,
          movement: 2,
          position: { x: 0, y: 0 },
          isDefeated: false,
          sidekickIds: ['f-arch-1'],
          effects: [],
        },
        {
          id: 'f-arch-1',
          ownerId: 'p1',
          name: 'Archer 1',
          heroId: 'yennenga',
          heroSlug: 'yennenga',
          type: FighterType.MINION,
          hasSidekick: false,
          health: 1,
          maxHealth: 2,
          movement: 2,
          position: { x: 1, y: 0 },
          isDefeated: false,
          effects: [],
        },
      ],
    });
    const packet = { fighterId: 'f-yen', amount: 2, combat: true };
    const p = yennengaDamagePending(state, packet);
    expect(p?.options?.length).toBe(2);
    expect(validArcherDamage(state, packet, { 'f-arch-1': 2 })).toBe(false);
    expect(validArcherDamage(state, packet, { 'f-arch-1': 1 })).toBe(true);
  });
});
