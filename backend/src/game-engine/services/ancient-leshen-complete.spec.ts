import {
  deserializeGameState,
  serializeGameState,
} from '../../games/game-state.service';
import { HeroAbilityRegistry } from '../abilities/hero-ability-registry';
import { ABILITY_CONFIGS } from '../abilities/ability-config';
import { getManeuverMovement } from '../abilities/ability-rules';
import { GenericHeroAbilityHandler } from '../abilities/generic-hero-ability.handler';
import { CardEffectExecutorService } from '../effects/card-effect-executor.service';
import { parseCardEffectTexts, type CardEffectTexts } from '../effects/effect-text-parser';
import { AdjacencyService } from '../engine/adjacency.service';
import { CombatResolverService } from '../engine/combat-resolver.service';
import { MovementService } from '../engine/movement.service';
import { ValueModifierService } from '../engine/value-modifier.service';
import {
  Card,
  CardType,
  Fighter,
  FighterType,
  GamePhase,
  GameState,
} from '../models';
import { AStarService, PathCacheService } from '../movement';
import { GameRulesValidator } from '../validators/game-rules.validator';
import { DeckManagementService } from './deck-management.service';
import { GameActionExecutorService } from './game-action-executor.service';

const metrics = {
  measureServiceDuration: async (_a: string, _b: string, run: () => Promise<unknown>) => run(),
  measureValidation: async (_a: string, run: () => unknown) => run(),
  incrementGameAction: jest.fn(),
  incrementError: jest.fn(),
} as any;

const adjacency = new AdjacencyService();
const abilities = new HeroAbilityRegistry();
const decks = new DeckManagementService(abilities);
for (const heroId of ['ancient-leshen', 'angel', 'sherlock-holmes', 'sinbad']) {
  const cfg = ABILITY_CONFIGS.find((config) => config.heroId === heroId);
  if (cfg) {
    abilities.registerExtended(
      new GenericHeroAbilityHandler(cfg, { deck: decks, zone: adjacency }),
    );
  }
}
const values = new ValueModifierService();
const effects = new CardEffectExecutorService(values, metrics, adjacency, decks, abilities);
const rules = new GameRulesValidator(adjacency);
const executor = new GameActionExecutorService(
  rules,
  new CombatResolverService(abilities, metrics),
  new MovementService(new AStarService(), new PathCacheService()),
  values,
  adjacency,
  metrics,
  decks,
  effects,
  abilities,
);

const now = new Date('2026-12-10T08:00:00.000Z');

function mkCard(id: string, name: string, stats: Partial<Card>, texts: CardEffectTexts = {}): Card {
  const parsed = parseCardEffectTexts(texts, id);
  expect(parsed.unsupported).toEqual([]);
  return {
    id,
    cardId: id,
    name,
    nameEn: name,
    nameRu: name,
    cardType: CardType.ATTACK,
    attackValue: 3,
    boostValue: 2,
    effects: parsed.effects,
    ...stats,
  };
}

function makeBoard(width = 6, height = 3) {
  const cells = Array.from({ length: height }, (_, y) =>
    Array.from({ length: width }, (_, x) => ({
      x,
      y,
      type: 'normal' as const,
      zone: x < 3 ? 'z1' : 'z2',
      zones: [x < 3 ? 'z1' : 'z2'],
      passable: true,
    })),
  );
  return { width, height, cells, doors: {}, fog: {}, tokens: {} };
}

function fighter(overrides: Partial<Fighter> & Pick<Fighter, 'id' | 'ownerId' | 'heroSlug' | 'name'>): Fighter {
  return {
    heroId: overrides.heroSlug,
    type: FighterType.HERO,
    health: 13,
    maxHealth: 13,
    movement: 1,
    position: { x: 1, y: 1 },
    effects: [],
    hasSidekick: false,
    ...overrides,
  };
}

function makeState(
  fighters: Fighter[],
  hands: Record<string, Card[]>,
  drawPiles: Record<string, Card[]> = {},
  extraMeta: Partial<GameState['metadata']> = {},
  playerIds: string[] = ['p1', 'p2'],
): GameState {
  const mkHand = (cards: Card[]) => ({
    cards: cards.map((c) => ({ ...c, isVisible: true })),
    maxSize: 7,
  });
  const mkDeck = (cards: Card[]) => ({
    cards,
    drawPile: cards,
    topCard: cards[0],
  });
  return {
    gameId: 'leshen-complete-test',
    sequenceNumber: 1,
    phase: GamePhase.ACTION_MANEUVER,
    currentTurnPlayerId: playerIds[0],
    turnCount: 1,
    players: playerIds.map((userId) => {
      const own = fighters.filter((f) => f.ownerId === userId);
      const hero = own.find((f) => f.type === FighterType.HERO) ?? own[0];
      return {
        userId,
        heroId: hero.heroId,
        fighterIds: own.map((f) => f.id),
        health: hero.health,
        maxHealth: hero.maxHealth,
        isAlive: true,
      };
    }),
    fighters,
    boardState: makeBoard(),
    handZones: Object.fromEntries(playerIds.map((id) => [id, mkHand(hands[id] ?? [])])),
    decks: Object.fromEntries(playerIds.map((id) => [id, mkDeck(drawPiles[id] ?? [])])),
    discardPiles: Object.fromEntries(playerIds.map((id) => [id, []])),
    metadata: {
      lastActionAt: now,
      lastActionBy: playerIds[0],
      version: 1,
      actionsRemaining: 2,
      turnStartPositions: Object.fromEntries(fighters.map((f) => [f.id, { ...f.position }])),
      ...extraMeta,
    },
  };
}

/** Build the complete canonical 30-card Ancient Leshen deck (11 unique cards, exact Postgres texts). */
function buildCanonicalLeshenDeck(prefix = 'leshen'): Card[] {
  const specs: Array<{
    key: string; name: string; count: number; stats: Partial<Card>; texts: CardEffectTexts;
  }> = [
    {
      key: 'command-the-forest', name: 'Command the forest', count: 2,
      stats: { cardType: CardType.ATTACK, attackValue: 4, boostValue: 2, bannerName: 'Any' },
      texts: { after: 'If you won the combat, your opponent discards 1 card.' },
    },
    {
      key: 'disturbing-howls', name: 'Disturbing howls', count: 3,
      stats: { cardType: CardType.ATTACK, attackValue: 1, boostValue: 1, bannerName: 'Wolf' },
      texts: { after: 'Move the opposing fighter up to 2 spaces. Gain 1 action.' },
    },
    {
      key: 'flock-of-birds', name: 'Flock of birds', count: 2,
      stats: { cardType: CardType.ATTACK, attackValue: 5, boostValue: 1, bannerName: 'Leshen' },
      texts: { after: 'You may place the Leshen in any space.' },
    },
    {
      key: 'harrying-strike', name: 'Harrying strike', count: 3,
      stats: { cardType: CardType.VERSATILE, attackValue: 2, defenseValue: 2, boostValue: 2, bannerName: 'Wolf' },
      texts: { during: "Add +2 to this card's value for each of your fighters adjacent to the opposing fighter." },
    },
    {
      key: 'nature-abounds', name: 'Nature abounds', count: 3,
      stats: { cardType: CardType.ATTACK, attackValue: 2, boostValue: 2, bannerName: 'Any' },
      texts: { after: 'Draw 1 card for each of your fighters adjacent to the opposing fighter.' },
    },
    {
      key: 'planted-feet', name: 'Planted feet', count: 3,
      stats: { cardType: CardType.VERSATILE, attackValue: 4, defenseValue: 4, boostValue: 3, bannerName: 'Any' },
      texts: { after: "If your fighter hasn't left their space this turn, draw 1 card." },
    },
    {
      key: 'primeval-guardian', name: 'Primeval guardian', count: 3,
      stats: { cardType: CardType.DEFENSE, attackValue: undefined, defenseValue: 5, boostValue: 2, bannerName: 'Leshen' },
      texts: {
        during: "Your opponent discards the top card of their deck. Add its BOOST value to their card's value.",
        after: 'Move each Wolf up to 3 spaces.',
      },
    },
    {
      key: 'primeval-slam', name: 'Primeval slam', count: 3,
      stats: { cardType: CardType.ATTACK, attackValue: 4, boostValue: 3, bannerName: 'Leshen' },
      texts: { after: "Summon a Wolf in the Leshen's zone. Then, move each Wolf up to 3 spaces." },
    },
    {
      key: 'strength-of-the-pack', name: 'Strength of the pack', count: 3,
      stats: { cardType: CardType.SCHEME, attackValue: undefined, boostValue: 1, bannerName: 'Leshen', text: "Summon a Wolf in the Leshen's zone." },
      texts: {
        fullText: "Summon a Wolf in the Leshen's zone.",
        ongoing: "At the start of your turn, the Leshen recovers 1 health.\nDiscard this card at the end of your turn if there are no Wolves in the Leshen's zone.",
      },
    },
    {
      key: 'vanish-into-murder', name: 'Vanish into murder', count: 2,
      stats: {
        cardType: CardType.SCHEME, attackValue: undefined, boostValue: 3, bannerName: 'Leshen',
        text: "Deal 1 damage to each opposing fighter in the Leshen's zone. Remove the Leshen from the board.\nAt the start of your next turn, place the Leshen in any space. Then, draw 1 card.",
      },
      texts: {
        fullText: "Deal 1 damage to each opposing fighter in the Leshen's zone. Remove the Leshen from the board.\nAt the start of your next turn, place the Leshen in any space. Then, draw 1 card.",
      },
    },
    {
      key: 'wily-fighting', name: 'Wily Fighting', count: 3,
      stats: { cardType: CardType.VERSATILE, attackValue: 3, defenseValue: 3, boostValue: 1, bannerName: 'Any' },
      texts: { after: 'Deal 1 damage to each opposing fighter adjacent to your fighter.' },
    },
  ];
  const deck: Card[] = [];
  for (const s of specs) {
    for (let i = 1; i <= s.count; i++) {
      deck.push(mkCard(`${prefix}-${s.key}-${i}`, s.name, { ...s.stats, cardId: s.key }, s.texts));
    }
  }
  return deck;
}

describe('Ancient Leshen — complete 11-card deck, Heart of the Forest precision & 4-player FFA', () => {
  it('canonical deck has 30 cards across 11 unique cards with 0 unsupported effects', () => {
    const deck = buildCanonicalLeshenDeck();
    expect(deck).toHaveLength(30);
    expect(new Set(deck.map((c) => c.cardId)).size).toBe(11);
  });

  it('Heart of the Forest: Wolf attacking first does NOT buff Leshen 1st attack; Leshen 2nd attack gets +3 + lastCombat.abilityAttackBonus even through Feint', async () => {
    const leshen = fighter({ id: 'p1-hero', ownerId: 'p1', heroSlug: 'ancient-leshen', name: 'Ancient Leshen', health: 13, maxHealth: 13, movement: 1, position: { x: 1, y: 1 }, hasSidekick: true });
    const wolf = fighter({ id: 'p1-sk0', ownerId: 'p1', heroSlug: 'ancient-leshen', type: FighterType.MINION, name: 'Wolf', health: 1, maxHealth: 1, movement: 3, position: { x: 2, y: 0 } });
    const enemy = fighter({ id: 'p2-hero', ownerId: 'p2', heroSlug: 'angel', name: 'Angel', health: 20, maxHealth: 20, movement: 2, position: { x: 2, y: 1 } });

    const howls = mkCard('howls', 'Disturbing howls', { cardType: CardType.ATTACK, attackValue: 1, boostValue: 1, bannerName: 'Wolf' }, { after: 'Move the opposing fighter up to 2 spaces. Gain 1 action.' });
    const atk1 = mkCard('cmd1', 'Command the forest', { cardType: CardType.ATTACK, attackValue: 4, boostValue: 2, bannerName: 'Any' }, { after: 'If you won the combat, your opponent discards 1 card.' });
    const atk2 = mkCard('cmd2', 'Command the forest', { cardType: CardType.ATTACK, attackValue: 4, boostValue: 2, bannerName: 'Any' }, { after: 'If you won the combat, your opponent discards 1 card.' });
    const feint = mkCard('feint', 'Feint', { cardType: CardType.VERSATILE, attackValue: 2, defenseValue: 2, boostValue: 1, bannerName: 'Any' }, { immediately: "Cancel all effects on your opponent's card." });
    const oppDef = mkCard('def', 'Regroup', { cardType: CardType.VERSATILE, attackValue: 1, defenseValue: 1, boostValue: 2, bannerName: 'Any' });

    const state0 = makeState([leshen, wolf, enemy], { p1: [howls, atk1, atk2], p2: [oppDef, feint] }, {}, { actionsRemaining: 2 });

    // 1) Wolf attacks first with Disturbing howls (gains +1 action -> still 2 actions left!)
    const wAtk = await executor.executeAttack({ gameId: state0.gameId, attackerId: 'p1-sk0', targetId: 'p2-hero', cardId: 'howls' }, { userId: 'p1', gameId: state0.gameId, currentState: state0, now });
    expect(wAtk.success).toBe(true);
    // Defender declines defense by resolving combat directly
    let s1 = (await executor.executeResolveCombat({ gameId: state0.gameId }, { userId: 'p2', gameId: state0.gameId, currentState: wAtk.gameState!, now })).gameState!;
    // Decline optional move of opposing fighter so Angel stays adjacent to Leshen
    if (s1.metadata.pendingEffects?.length) {
      s1 = (await executor.executeDeclinePendingEffect({ gameId: state0.gameId, effectId: s1.metadata.pendingEffects[0].id }, { userId: 'p1', gameId: state0.gameId, currentState: s1, now })).gameState!;
    }
    expect(s1.metadata.attackedFighterIdsThisTurn).toEqual(['p1-sk0']);
    expect(s1.metadata.actionsRemaining).toBe(2);

    // 2) Ancient Leshen's FIRST attack this turn -> MUST NOT get +3 because only Wolf attacked so far!
    const l1Atk = await executor.executeAttack({ gameId: state0.gameId, attackerId: 'p1-hero', targetId: 'p2-hero', cardId: 'cmd1' }, { userId: 'p1', gameId: state0.gameId, currentState: s1, now });
    expect(l1Atk.success).toBe(true);
    const l1Def = await executor.executePlayDefense({ gameId: state0.gameId, cardId: 'def' }, { userId: 'p2', gameId: state0.gameId, currentState: l1Atk.gameState!, now });
    expect(l1Def.success).toBe(true);
    const l1Res = await executor.executeResolveCombat({ gameId: state0.gameId }, { userId: 'p1', gameId: state0.gameId, currentState: l1Def.gameState!, now });
    expect(l1Res.success).toBe(true);
    let s2 = l1Res.gameState!;
    // Command the forest won combat (4 vs 1 -> 3 dmg) and opened opponent DISCARD_CARDS choice;
    // give p2 a dummy discardable card so feint remains for attack #2, then resolve to finalize lastCombat
    if (s2.metadata.pendingEffects?.length) {
      const dummy = { ...mkCard('dummy-disc', 'Dummy', { cardType: CardType.VERSATILE, attackValue: 1, defenseValue: 1, boostValue: 1 }), isVisible: true };
      s2 = { ...s2, handZones: { ...s2.handZones, p2: { ...s2.handZones.p2, cards: [...s2.handZones.p2.cards, dummy] } } };
      s2 = (await executor.executeResolvePendingEffect({ gameId: state0.gameId, effectId: s2.metadata.pendingEffects[0].id, cardIds: ['dummy-disc'] }, { userId: 'p2', gameId: state0.gameId, currentState: s2, now })).gameState!;
    }
    expect(s2.metadata.lastCombat?.finalAttack).toBe(4); // NO +3!
    expect(s2.metadata.lastCombat?.abilityAttackBonus).toBeUndefined();
    // Round-trip serialization preserves attackedFighterIdsThisTurn
    const rt = deserializeGameState(serializeGameState(s2));
    expect(rt.metadata.attackedFighterIdsThisTurn).toEqual(['p1-sk0', 'p1-hero']);

    // 3) Ancient Leshen's SECOND attack this turn, defended by FEINT -> MUST get +3 (4 + 3 = 7 vs 2 -> 5 dmg) and populate lastCombat.abilityAttackBonus!
    const l2Atk = await executor.executeAttack({ gameId: state0.gameId, attackerId: 'p1-hero', targetId: 'p2-hero', cardId: 'cmd2' }, { userId: 'p1', gameId: state0.gameId, currentState: rt, now });
    expect(l2Atk.success).toBe(true);
    const l2Def = await executor.executePlayDefense({ gameId: state0.gameId, cardId: 'feint' }, { userId: 'p2', gameId: state0.gameId, currentState: l2Atk.gameState!, now });
    expect(l2Def.success).toBe(true);
    const l2Res = await executor.executeResolveCombat({ gameId: state0.gameId }, { userId: 'p1', gameId: state0.gameId, currentState: l2Def.gameState!, now });
    expect(l2Res.success).toBe(true);
    let s3 = l2Res.gameState!;
    if (s3.metadata.pendingEffects?.length) {
      const dummy2 = { ...mkCard('dummy-disc-2', 'Dummy2', { cardType: CardType.VERSATILE, attackValue: 1, defenseValue: 1, boostValue: 1 }), isVisible: true };
      s3 = { ...s3, handZones: { ...s3.handZones, p2: { ...s3.handZones.p2, cards: [...s3.handZones.p2.cards, dummy2] } } };
      s3 = (await executor.executeResolvePendingEffect({ gameId: state0.gameId, effectId: s3.metadata.pendingEffects[0].id, cardIds: ['dummy-disc-2'] }, { userId: 'p2', gameId: state0.gameId, currentState: s3, now })).gameState!;
    }
    expect(s3.metadata.lastCombat?.finalAttack).toBe(7); // 4 + 3 Heart of the Forest (uncancellable by Feint!)
    expect(s3.metadata.lastCombat?.defenderDamage).toBe(5); // 7 - 2
    expect(s3.metadata.lastCombat?.abilityAttackBonus).toBe(3);
    expect(s3.metadata.lastCombat?.abilityAttackName).toBe('Heart of the Forest');
    // Turn ended (actionsRemaining reached 0) -> attackedFighterIdsThisTurn cleared for next turn!
    expect(s3.currentTurnPlayerId).toBe('p2');
    expect(s3.metadata.attackedFighterIdsThisTurn).toBeUndefined();
  });

  it('exercises remaining unique cards & edge cases: Command the forest, Flock of birds teleport, Wily Fighting AoE, Primeval guardian with empty opponent deck', async () => {
    const leshen = fighter({ id: 'p1-hero', ownerId: 'p1', heroSlug: 'ancient-leshen', name: 'Ancient Leshen', health: 13, maxHealth: 13, movement: 1, position: { x: 1, y: 1 }, hasSidekick: true });
    const wolf = fighter({ id: 'p1-sk0', ownerId: 'p1', heroSlug: 'ancient-leshen', type: FighterType.MINION, name: 'Wolf', health: 1, maxHealth: 1, movement: 3, position: { x: 0, y: 1 } });
    const oppHero = fighter({ id: 'p2-hero', ownerId: 'p2', heroSlug: 'angel', name: 'Angel', health: 16, maxHealth: 16, movement: 2, position: { x: 2, y: 1 } });
    const oppSk = fighter({ id: 'p2-sk0', ownerId: 'p2', heroSlug: 'angel', type: FighterType.MINION, name: 'Faith', health: 8, maxHealth: 8, movement: 2, position: { x: 1, y: 0 } });

    const deck = buildCanonicalLeshenDeck();
    const flock = deck.find((c) => c.cardId === 'flock-of-birds')!;
    const wily = deck.find((c) => c.cardId === 'wily-fighting')!;
    const guardian = deck.find((c) => c.cardId === 'primeval-guardian')!;
    const oppAtk = mkCard('opp-a', 'Strike', { cardType: CardType.ATTACK, attackValue: 4, boostValue: 2 });

    // A) Flock of birds: attack 5 + optional teleport to any space (e.g. (5,2))
    const sFlock = makeState([leshen, wolf, oppHero, oppSk], { p1: [flock], p2: [] });
    const f1 = await executor.executeAttack({ gameId: sFlock.gameId, attackerId: 'p1-hero', targetId: 'p2-hero', cardId: flock.id }, { userId: 'p1', gameId: sFlock.gameId, currentState: sFlock, now });
    const f3 = await executor.executeResolveCombat({ gameId: sFlock.gameId }, { userId: 'p2', gameId: sFlock.gameId, currentState: f1.gameState!, now });
    expect(f3.gameState!.fighters.find((f) => f.id === 'p2-hero')!.health).toBe(11);
    const tpPending = f3.gameState!.metadata.pendingEffects![0];
    expect(tpPending.type).toBe('PLACE');
    const f4 = await executor.executeResolvePendingEffect({ gameId: sFlock.gameId, effectId: tpPending.id, fighterId: 'p1-hero', x: 5, y: 2 }, { userId: 'p1', gameId: sFlock.gameId, currentState: f3.gameState!, now });
    expect(f4.success).toBe(true);
    expect(f4.gameState!.fighters.find((f) => f.id === 'p1-hero')!.position).toEqual({ x: 5, y: 2 });

    // B) Wily Fighting: deals 1 AFTER COMBAT damage to BOTH adjacent enemies (Angel at (2,1) and Faith at (1,0))
    const sWily = makeState([leshen, wolf, oppHero, oppSk], { p1: [wily], p2: [] });
    const w1 = await executor.executeAttack({ gameId: sWily.gameId, attackerId: 'p1-hero', targetId: 'p2-hero', cardId: wily.id }, { userId: 'p1', gameId: sWily.gameId, currentState: sWily, now });
    const w3 = await executor.executeResolveCombat({ gameId: sWily.gameId }, { userId: 'p2', gameId: sWily.gameId, currentState: w1.gameState!, now });
    expect(w3.gameState!.fighters.find((f) => f.id === 'p2-hero')!.health).toBe(16 - 3 - 1);
    expect(w3.gameState!.fighters.find((f) => f.id === 'p2-sk0')!.health).toBe(8 - 1);

    // C) Primeval guardian when opponent deck is EMPTY -> gracefully adds +0 (no error/crash) and still opens Move Wolf
    const sEmpty = makeState([leshen, wolf, oppHero], { p1: [guardian], p2: [oppAtk] }, { p1: [], p2: [] }, { actionsRemaining: 2 }, ['p2', 'p1']);
    const g1 = await executor.executeAttack({ gameId: sEmpty.gameId, attackerId: 'p2-hero', targetId: 'p1-hero', cardId: oppAtk.id }, { userId: 'p2', gameId: sEmpty.gameId, currentState: sEmpty, now });
    const g2 = await executor.executePlayDefense({ gameId: sEmpty.gameId, cardId: guardian.id }, { userId: 'p1', gameId: sEmpty.gameId, currentState: g1.gameState!, now });
    const g3 = await executor.executeResolveCombat({ gameId: sEmpty.gameId }, { userId: 'p2', gameId: sEmpty.gameId, currentState: g2.gameState!, now });
    expect(g3.success).toBe(true);
    const wolfMove = g3.gameState!.metadata.pendingEffects?.find((p) => p.type === 'MOVE' && p.fighterIds?.includes('p1-sk0'));
    expect(wolfMove).toBeDefined();
    expect(getManeuverMovement(g3.gameState!, wolf)).toBe(3);
    // Decline Wolf's optional move -> finalizes lastCombat with 4 ATK vs 5 DEF -> 0 dmg!
    const g4 = await executor.executeDeclinePendingEffect({ gameId: sEmpty.gameId, effectId: wolfMove!.id }, { userId: 'p1', gameId: sEmpty.gameId, currentState: g3.gameState!, now });
    expect(g4.success).toBe(true);
    expect(g4.gameState!.metadata.lastCombat?.finalAttack).toBe(4);
    expect(g4.gameState!.metadata.lastCombat?.defenderDamage).toBe(0); // 4 vs 5
  });

  it('plays a complete 4-player Free-For-All (FFA) tournament match (Ancient Leshen vs Angel vs Sherlock Holmes vs Sinbad) to GAME_OVER with zero errors', async () => {
    const playerIds = ['p1', 'p2', 'p3', 'p4'];
    const fighters: Fighter[] = [
      fighter({ id: 'f-0-hero', ownerId: 'p1', heroSlug: 'ancient-leshen', name: 'Ancient Leshen', health: 13, maxHealth: 13, movement: 1, position: { x: 1, y: 1 }, hasSidekick: true }),
      fighter({ id: 'f-0-sk0', ownerId: 'p1', heroSlug: 'ancient-leshen', type: FighterType.MINION, name: 'Wolf', health: 1, maxHealth: 1, movement: 3, position: { x: 0, y: 1 } }),
      fighter({ id: 'f-0-sk1', ownerId: 'p1', heroSlug: 'ancient-leshen', type: FighterType.MINION, name: 'Wolf', health: 1, maxHealth: 1, movement: 3, position: { x: 1, y: 0 } }),
      fighter({ id: 'f-1-hero', ownerId: 'p2', heroSlug: 'angel', name: 'Angel', health: 10, maxHealth: 16, movement: 2, position: { x: 2, y: 1 } }),
      fighter({ id: 'f-2-hero', ownerId: 'p3', heroSlug: 'sherlock-holmes', name: 'Sherlock Holmes', health: 10, maxHealth: 16, movement: 2, position: { x: 2, y: 2 } }),
      fighter({ id: 'f-3-hero', ownerId: 'p4', heroSlug: 'sinbad', name: 'Sinbad', health: 10, maxHealth: 15, movement: 2, position: { x: 1, y: 2 } }),
    ];

    const leshenFull = buildCanonicalLeshenDeck('ffa');
    const makeGenericDeck = (tag: string): Card[] =>
      Array.from({ length: 24 }, (_, i) =>
        mkCard(`${tag}-${i}`, `Strike ${i}`, {
          cardType: i % 3 === 0 ? CardType.VERSATILE : CardType.ATTACK,
          attackValue: 3 + (i % 2),
          defenseValue: i % 3 === 0 ? 2 : undefined,
          boostValue: 2,
          bannerName: 'Any',
        }),
      );

    const decksByPlayer: Record<string, Card[]> = {
      p1: leshenFull.slice(5),
      p2: makeGenericDeck('p2').slice(5),
      p3: makeGenericDeck('p3').slice(5),
      p4: makeGenericDeck('p4').slice(5),
    };
    const handsByPlayer: Record<string, Card[]> = {
      p1: leshenFull.slice(0, 5),
      p2: makeGenericDeck('p2').slice(0, 5),
      p3: makeGenericDeck('p3').slice(0, 5),
      p4: makeGenericDeck('p4').slice(0, 5),
    };

    let state = makeState(fighters, handsByPlayer, decksByPlayer, { actionsRemaining: 2 }, playerIds);
    let steps = 0;
    const playersTurned = new Set<string>();
    const leshenCardsPlayed = new Set<string>();

    while (state.phase !== GamePhase.GAME_OVER && steps < 400) {
      steps++;
      const pId = state.currentTurnPlayerId;
      playersTurned.add(pId);

      // 1) Resolve pending hand discard
      if (state.metadata.pendingHandDiscard) {
        const pd = state.metadata.pendingHandDiscard;
        const hand = state.handZones[pd.playerId]?.cards ?? [];
        const pick = hand.slice(0, pd.count).map((c) => c.id);
        const res = await executor.executeDiscardToLimit(
          { gameId: state.gameId, pendingId: pd.id, cardIds: pick },
          { userId: pd.playerId, gameId: state.gameId, currentState: state, now },
        );
        expect(res.success).toBe(true);
        state = res.gameState!;
        continue;
      }

      // 2) Resolve any pending effect
      if (state.metadata.pendingEffects?.length) {
        const pe = state.metadata.pendingEffects[0];
        if (pe.optional) {
          const dec = await executor.executeDeclinePendingEffect(
            { gameId: state.gameId, effectId: pe.id },
            { userId: pe.playerId, gameId: state.gameId, currentState: state, now },
          );
          expect(dec.success).toBe(true);
          state = dec.gameState!;
          continue;
        }
        const fb = await executor.buildSystemPendingFallback(pe, state);
        if (fb) {
          const res = await executor.executeResolvePendingEffect(
            { gameId: state.gameId, effectId: pe.id, ...fb },
            { userId: pe.playerId, gameId: state.gameId, currentState: state, now },
          );
          expect(res.success).toBe(true);
          state = res.gameState!;
        } else {
          const dec = await executor.executeDeclinePendingEffect(
            { gameId: state.gameId, effectId: pe.id },
            { userId: pe.playerId, gameId: state.gameId, currentState: state, now },
          );
          expect(dec.success).toBe(true);
          state = dec.gameState!;
        }
        continue;
      }

      // 3) Resolve combat if in COMBAT / COMBAT_RESOLVE
      if (state.phase === GamePhase.COMBAT && state.metadata.combatInfo) {
        const ci = state.metadata.combatInfo;
        const defHand = state.handZones[ci.defenderId]?.cards ?? [];
        const defFighter = state.fighters.find((f) => f.id === ci.targetFighterId)!;
        const defCard = defHand.find(
          (c) => (c.cardType === CardType.DEFENSE || c.cardType === CardType.VERSATILE) && rules.validateBanner(state, c, defFighter).valid,
        );
        if (defCard) {
          const dRes = await executor.executePlayDefense(
            { gameId: state.gameId, cardId: defCard.id },
            { userId: ci.defenderId, gameId: state.gameId, currentState: state, now },
          );
          expect(dRes.success).toBe(true);
          if (ci.defenderId === 'p1' && defCard.cardId) leshenCardsPlayed.add(defCard.cardId);
          state = dRes.gameState!;
        } else {
          const rRes = await executor.executeResolveCombat(
            { gameId: state.gameId },
            { userId: ci.defenderId, gameId: state.gameId, currentState: state, now },
          );
          expect(rRes.success).toBe(true);
          state = rRes.gameState!;
        }
        continue;
      }
      if (state.phase === GamePhase.COMBAT_RESOLVE && state.metadata.combatInfo) {
        const attackerOwner = state.fighters.find((f) => f.id === state.metadata.combatInfo!.attackerId)!.ownerId;
        const rRes = await executor.executeResolveCombat(
          { gameId: state.gameId },
          { userId: attackerOwner, gameId: state.gameId, currentState: state, now },
        );
        expect(rRes.success).toBe(true);
        state = rRes.gameState!;
        continue;
      }

      // 4) Resolve pending maneuver
      if (state.metadata.pendingManeuver) {
        const pm = state.metadata.pendingManeuver;
        const mRes = await executor.executeManeuver(
          { gameId: state.gameId, maneuverId: pm.id, moves: [] },
          { userId: pm.playerId, gameId: state.gameId, currentState: state, now },
        );
        expect(mRes.success).toBe(true);
        state = mRes.gameState!;
        continue;
      }

      // 5) Action phase: play scheme, or attack adjacent enemy, or maneuver
      const hand = state.handZones[pId]?.cards ?? [];
      const ownLiving = state.fighters.filter((f) => f.ownerId === pId && f.health > 0 && !f.isDefeated && f.position.x >= 0);
      const enemies = state.fighters.filter((f) => f.ownerId !== pId && f.health > 0 && !f.isDefeated && f.position.x >= 0);

      // Prefer playing a legal SCHEME if Leshen has one
      const scheme = hand.find((c) => c.cardType === CardType.SCHEME && ownLiving.some((f) => rules.validateBanner(state, c, f).valid));
      if (scheme && pId === 'p1') {
        const sRes = await executor.executePlayScheme(
          { gameId: state.gameId, cardId: scheme.id },
          { userId: pId, gameId: state.gameId, currentState: state, now },
        );
        if (sRes.success) {
          if (scheme.cardId) leshenCardsPlayed.add(scheme.cardId);
          state = sRes.gameState!;
          continue;
        }
      }

      // Try attacking any adjacent enemy
      let attacked = false;
      for (const att of ownLiving) {
        const atkCard = hand.find((c) => (c.cardType === CardType.ATTACK || c.cardType === CardType.VERSATILE) && rules.validateBanner(state, c, att).valid);
        if (!atkCard) continue;
        for (const tgt of enemies) {
          if (Math.abs(att.position.x - tgt.position.x) + Math.abs(att.position.y - tgt.position.y) === 1) {
            const aRes = await executor.executeAttack(
              { gameId: state.gameId, attackerId: att.id, targetId: tgt.id, cardId: atkCard.id },
              { userId: pId, gameId: state.gameId, currentState: state, now },
            );
            if (aRes.success) {
              if (pId === 'p1' && atkCard.cardId) leshenCardsPlayed.add(atkCard.cardId);
              state = aRes.gameState!;
              attacked = true;
              break;
            }
          }
        }
        if (attacked) break;
      }
      if (attacked) continue;

      // Otherwise maneuver (begin + commit)
      const bRes = await executor.executeBeginManeuver(
        { gameId: state.gameId, expectedSequenceNumber: state.sequenceNumber },
        { userId: pId, gameId: state.gameId, currentState: state, now },
      );
      expect(bRes.success).toBe(true);
      state = bRes.gameState!;
    }

    expect(state.phase).toBe(GamePhase.GAME_OVER);
    expect(state.metadata.winnerId).toBeDefined();
    expect(playersTurned.size).toBe(4); // All 4 FFA players took turns!
    expect(state.players.filter((p) => p.isAlive)).toHaveLength(1);
    expect(leshenCardsPlayed.size).toBeGreaterThanOrEqual(4);
    // Final serialization round-trip succeeds cleanly on 4-player FFA terminal state
    const rt = deserializeGameState(serializeGameState(state));
    expect(rt.phase).toBe(GamePhase.GAME_OVER);
    expect(rt.players).toHaveLength(4);
  });
});
