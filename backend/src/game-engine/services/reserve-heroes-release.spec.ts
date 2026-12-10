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
for (const heroId of ['alice', 'bigfoot', 'angel', 'ancient-leshen']) {
  abilities.registerExtended(
    new GenericHeroAbilityHandler(
      ABILITY_CONFIGS.find((config) => config.heroId === heroId)!,
      { deck: decks, zone: adjacency },
    ),
  );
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

const now = new Date('2026-11-30T12:00:00.000Z');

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

function makeBoard(width = 6, height = 2) {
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

function makeState(
  fighters: Fighter[],
  hands: Record<string, Card[]>,
  drawPiles: Record<string, Card[]> = {},
  extraMeta: Partial<GameState['metadata']> = {},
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
    gameId: 'reserve-release-test',
    sequenceNumber: 1,
    phase: GamePhase.ACTION_MANEUVER,
    currentTurnPlayerId: 'p1',
    turnCount: 1,
    players: ['p1', 'p2'].map((userId) => {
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
    decks: { p1: mkDeck(drawPiles.p1 ?? []), p2: mkDeck(drawPiles.p2 ?? []) },
    discardPiles: { p1: [], p2: [] },
    handZones: { p1: mkHand(hands.p1 ?? []), p2: mkHand(hands.p2 ?? []) },
    boardState: makeBoard(),
    metadata: {
      lastActionAt: now,
      lastActionBy: 'p1',
      version: 1,
      actionsRemaining: 2,
      turnStartPositions: Object.fromEntries(fighters.map((f) => [f.id, { ...f.position }])),
      ...extraMeta,
    },
  };
}

function fighter(partial: Partial<Fighter> & Pick<Fighter, 'id' | 'ownerId' | 'name' | 'position'>): Fighter {
  return {
    heroId: partial.heroSlug ?? 'alice',
    heroSlug: partial.heroSlug ?? 'alice',
    type: FighterType.HERO,
    health: 13,
    maxHealth: 13,
    effects: [],
    hasSidekick: false,
    movement: 2,
    attackType: 'melee',
    ...partial,
  };
}

describe('Reserve heroes release (Alice, Bigfoot, Angel, Ancient Leshen)', () => {
  it('Alice: Jaws That Bite targets fighter adjacent to The Jabberwock; Snicker-Snack discards from opponent hand on win', async () => {
    const jaws = mkCard(
      'jaws',
      'Jaws That Bite',
      { cardType: CardType.ATTACK, attackValue: 4, bannerName: 'The Jabberwock' },
      { after: ' Deal 2 damage to any one fighter adjacent to the Jabberwock.' },
    );
    const snicker = mkCard(
      'snicker',
      'Snicker-Snack',
      { cardType: CardType.ATTACK, attackValue: 3, boostValue: 4, bannerName: 'Alice' },
      { after: " If you won the combat, look at your opponent's hand and choose 1 card for them to discard." },
    );
    const defWeak = mkCard('def1', 'Weak Def', { cardType: CardType.DEFENSE, defenseValue: 1, bannerName: 'Any' });
    const oppKeep = mkCard('opp-keep', 'Keep Me', { cardType: CardType.VERSATILE, attackValue: 3, defenseValue: 3, bannerName: 'Any' });

    const state = makeState(
      [
        fighter({ id: 'p1-hero', ownerId: 'p1', heroSlug: 'alice', name: 'Alice', position: { x: 0, y: 0 }, hasSidekick: true }),
        fighter({ id: 'p1-sk0', ownerId: 'p1', heroSlug: 'alice', type: FighterType.MINION, name: 'The Jabberwock', health: 8, maxHealth: 8, position: { x: 1, y: 0 } }),
        fighter({ id: 'p2-hero', ownerId: 'p2', heroSlug: 'bigfoot', name: 'Bigfoot', health: 16, maxHealth: 16, position: { x: 2, y: 0 } }),
      ],
      { p1: [jaws, snicker], p2: [defWeak, oppKeep] },
      {},
      { heroStances: { p1: 'big' } },
    );

    // 1) Jabberwock attacks Bigfoot with Jaws That Bite -> opens TARGET_FIGHTER adjacent to Jabberwock (Alice & Bigfoot)
    const atk1 = await executor.executeAttack(
      { gameId: state.gameId, attackerId: 'p1-sk0', targetId: 'p2-hero', cardId: 'jaws' },
      { userId: 'p1', gameId: state.gameId, currentState: state, now },
    );
    expect(atk1.success).toBe(true);
    const def1 = await executor.executePlayDefense(
      { gameId: state.gameId, cardId: 'def1' },
      { userId: 'p2', gameId: state.gameId, currentState: atk1.gameState!, now },
    );
    expect(def1.success).toBe(true);
    const res1 = await executor.executeResolveCombat(
      { gameId: state.gameId },
      { userId: 'p1', gameId: state.gameId, currentState: def1.gameState!, now },
    );
    expect(res1.success).toBe(true);
    const pendingTarget = res1.gameState!.metadata.pendingEffects?.[0];
    expect(pendingTarget?.type).toBe('TARGET_FIGHTER');
    expect(pendingTarget?.targetFighterIds).toEqual(expect.arrayContaining(['p1-hero', 'p2-hero']));
    const chosen = await executor.executeResolvePendingEffect(
      { gameId: state.gameId, effectId: pendingTarget!.id, fighterId: 'p2-hero' },
      { userId: 'p1', gameId: state.gameId, currentState: res1.gameState!, now },
    );
    expect(chosen.success).toBe(true);
    // Bigfoot took 3 combat damage (4 - 1) + 2 from Jaws That Bite = 5 -> 11 HP
    expect(chosen.gameState!.fighters.find((f) => f.id === 'p2-hero')!.health).toBe(11);

    // 2) Alice (BIG +2 -> 5 ATK) attacks adjacent Bigfoot with Snicker-Snack (no defense) -> wins combat, chooses oppKeep to discard
    const nextState: GameState = {
      ...chosen.gameState!,
      fighters: chosen.gameState!.fighters.map((f) =>
        f.id === 'p1-hero' ? { ...f, position: { x: 2, y: 1 } } : f,
      ),
    };
    const atk2 = await executor.executeAttack(
      { gameId: state.gameId, attackerId: 'p1-hero', targetId: 'p2-hero', cardId: 'snicker' },
      { userId: 'p1', gameId: state.gameId, currentState: nextState, now },
    );
    expect(atk2.success).toBe(true);
    const res2 = await executor.executeResolveCombat(
      { gameId: state.gameId },
      { userId: 'p2', gameId: state.gameId, currentState: atk2.gameState!, now },
    );
    const discardChoice = res2.gameState!.metadata.pendingEffects?.[0];
    expect(discardChoice?.type).toBe('REVEALED_CARD_CHOICE');
    expect(discardChoice?.cardChoice).toBe('DISCARD_FROM_OPPONENT_HAND');
    const resolvedDiscard = await executor.executeResolvePendingEffect(
      { gameId: state.gameId, effectId: discardChoice!.id, cardIds: ['opp-keep'] },
      { userId: 'p1', gameId: state.gameId, currentState: res2.gameState!, now },
    );
    expect(resolvedDiscard.success).toBe(true);
    expect(resolvedDiscard.gameState!.handZones.p2.cards.map((c) => c.id)).not.toContain('opp-keep');
    expect(resolvedDiscard.gameState!.discardPiles.p2.map((c) => c.id)).toContain('opp-keep');
  });

  it('Bigfoot: Jackalope Horns moves through enemies then deals 2 damage adjacent to Jackalope; Disengage places in own zone; Savagery deals AoE on win', async () => {
    const horns = mkCard(
      'horns',
      'Jackalope Horns',
      { cardType: CardType.SCHEME, attackValue: undefined, boostValue: 2, bannerName: 'The Jackalope', text: 'Move the Jackalope up to 5 spaces. You may move the Jackalope through spaces containing opposing fighters. Then deal 2 damage to any one fighter adjacent to the Jackalope.' },
      { fullText: 'Move the Jackalope up to 5 spaces. You may move the Jackalope through spaces containing opposing fighters. Then deal 2 damage to any one fighter adjacent to the Jackalope.' },
    );
    const disengage = mkCard(
      'disengage',
      'Disengage',
      { cardType: CardType.ATTACK, attackValue: 4, boostValue: 2, bannerName: 'Any' },
      { after: " Choose an empty space in this fighter's zone. Place this fighter in that space." },
    );
    const savagery = mkCard(
      'savagery',
      'Savagery',
      { cardType: CardType.ATTACK, attackValue: 4, boostValue: 3, bannerName: 'Bigfoot' },
      { after: ' If you won the combat, deal 1 damage to each fighter adjacent to Bigfoot.' },
    );

    const state = makeState(
      [
        fighter({ id: 'p1-hero', ownerId: 'p1', heroSlug: 'bigfoot', name: 'Bigfoot', health: 16, maxHealth: 16, movement: 3, position: { x: 0, y: 1 }, hasSidekick: true }),
        fighter({ id: 'p1-sk0', ownerId: 'p1', heroSlug: 'bigfoot', type: FighterType.MINION, name: 'The Jackalope', health: 6, maxHealth: 6, movement: 3, position: { x: 0, y: 0 } }),
        fighter({ id: 'p2-hero', ownerId: 'p2', heroSlug: 'angel', name: 'Angel', health: 16, maxHealth: 16, position: { x: 1, y: 0 } }),
        fighter({ id: 'p2-sk0', ownerId: 'p2', heroSlug: 'angel', type: FighterType.MINION, name: 'Faith', health: 8, maxHealth: 8, position: { x: 3, y: 0 } }),
      ],
      { p1: [horns, disengage, savagery], p2: [] },
    );

    // 1) Play Jackalope Horns: Jackalope starts at (0,0), passes THROUGH Angel at (1,0) to land at (2,0) adjacent to Faith at (3,0)!
    const scheme = await executor.executePlayScheme(
      { gameId: state.gameId, cardId: 'horns' },
      { userId: 'p1', gameId: state.gameId, currentState: state, now },
    );
    expect(scheme.success).toBe(true);
    const movePending = scheme.gameState!.metadata.pendingEffects?.[0];
    expect(movePending?.type).toBe('MOVE');
    expect(movePending?.canPassThroughEnemies).toBe(true);
    const moved = await executor.executeResolvePendingEffect(
      { gameId: state.gameId, effectId: movePending!.id, fighterId: 'p1-sk0', x: 2, y: 0 },
      { userId: 'p1', gameId: state.gameId, currentState: scheme.gameState!, now },
    );
    expect(moved.success).toBe(true);
    // Now waitForChoice triggered the damage effect AFTER move -> Faith at (3,0) AND Angel at (1,0) are adjacent to (2,0)
    const dmgPending = moved.gameState!.metadata.pendingEffects?.[0];
    expect(dmgPending?.type).toBe('TARGET_FIGHTER');
    expect(dmgPending?.targetFighterIds).toEqual(expect.arrayContaining(['p2-hero', 'p2-sk0']));
    const hitFaith = await executor.executeResolvePendingEffect(
      { gameId: state.gameId, effectId: dmgPending!.id, fighterId: 'p2-sk0' },
      { userId: 'p1', gameId: state.gameId, currentState: moved.gameState!, now },
    );
    expect(hitFaith.success).toBe(true);
    expect(hitFaith.gameState!.fighters.find((f) => f.id === 'p2-sk0')!.health).toBe(6);

    // 2) Bigfoot attacks Angel with Disengage -> must place in Bigfoot's zone (z1: x < 3), rejecting z2 (x >= 3)
    const stateNear = {
      ...hitFaith.gameState!,
      metadata: { ...hitFaith.gameState!.metadata, actionsRemaining: 2 },
      fighters: hitFaith.gameState!.fighters.map((f) =>
        f.id === 'p1-hero' ? { ...f, position: { x: 1, y: 1 } } : f,
      ),
    };
    const atkD = await executor.executeAttack(
      { gameId: state.gameId, attackerId: 'p1-hero', targetId: 'p2-hero', cardId: 'disengage' },
      { userId: 'p1', gameId: state.gameId, currentState: stateNear, now },
    );
    const resD = await executor.executeResolveCombat(
      { gameId: state.gameId },
      { userId: 'p2', gameId: state.gameId, currentState: atkD.gameState!, now },
    );
    const placePending = resD.gameState!.metadata.pendingEffects?.[0];
    expect(placePending?.type).toBe('PLACE');
    expect(placePending?.zoneFighterId).toBe('p1-hero');
    const badPlace = await executor.executeResolvePendingEffect(
      { gameId: state.gameId, effectId: placePending!.id, fighterId: 'p1-hero', x: 4, y: 1 },
      { userId: 'p1', gameId: state.gameId, currentState: resD.gameState!, now },
    );
    expect(badPlace.success).toBe(false);
    const goodPlace = await executor.executeResolvePendingEffect(
      { gameId: state.gameId, effectId: placePending!.id, fighterId: 'p1-hero', x: 0, y: 1 },
      { userId: 'p1', gameId: state.gameId, currentState: resD.gameState!, now },
    );
    expect(goodPlace.success).toBe(true);
    expect(goodPlace.gameState!.fighters.find((f) => f.id === 'p1-hero')!.position).toEqual({ x: 0, y: 1 });
  });

  it('Angel & Faith: Killer of the Dead chooses opposing fighter adjacent to Faith; Brooding & Fallen Grace trigger on combat loss (including Faith attacking)', async () => {
    const killer = mkCard(
      'killer',
      'Killer of the Dead',
      { cardType: CardType.SCHEME, attackValue: undefined, boostValue: 3, bannerName: 'Faith', text: 'Deal 2 damage to one opposing fighter adjacent to Faith.' },
      { fullText: 'Deal 2 damage to one opposing fighter adjacent to Faith.' },
    );
    const brooding = mkCard(
      'brooding',
      'Brooding',
      { cardType: CardType.VERSATILE, attackValue: 3, defenseValue: 3, boostValue: 2, bannerName: 'Angel' },
      { after: ' If you lost the combat, the opposing fighter takes 1 damage.' },
    );
    const rogue = mkCard(
      'rogue',
      'The Rogue Slayer',
      { cardType: CardType.VERSATILE, attackValue: 3, defenseValue: 3, boostValue: 3, bannerName: 'Faith' },
      { after: ' Deal 1 damage to each opposing fighter adjacent to Faith.' },
    );
    const strongDef1 = mkCard('sdef1', 'Big Def 1', { cardType: CardType.DEFENSE, defenseValue: 5, bannerName: 'Any' });
    const strongDef2 = mkCard('sdef2', 'Big Def 2', { cardType: CardType.DEFENSE, defenseValue: 5, bannerName: 'Any' });
    const draw1 = mkCard('d1', 'Draw 1', { bannerName: 'Any' });
    const draw2 = mkCard('d2', 'Draw 2', { bannerName: 'Any' });

    const state = makeState(
      [
        fighter({ id: 'p1-hero', ownerId: 'p1', heroSlug: 'angel', name: 'Angel', health: 16, maxHealth: 16, position: { x: 0, y: 1 }, hasSidekick: true }),
        fighter({ id: 'p1-sk0', ownerId: 'p1', heroSlug: 'angel', type: FighterType.MINION, name: 'Faith', health: 8, maxHealth: 8, position: { x: 1, y: 0 } }),
        fighter({ id: 'p2-hero', ownerId: 'p2', heroSlug: 'alice', name: 'Alice', health: 13, maxHealth: 13, position: { x: 0, y: 0 } }),
        fighter({ id: 'p2-sk0', ownerId: 'p2', heroSlug: 'alice', type: FighterType.MINION, name: 'The Jabberwock', health: 8, maxHealth: 8, position: { x: 2, y: 0 } }),
      ],
      { p1: [killer, brooding, rogue], p2: [strongDef1, strongDef2] },
      { p1: [draw1, draw2] },
    );

    // 1) Killer of the Dead: Faith at (1,0) is adjacent to Alice (0,0) and Jabberwock (2,0) -> player chooses among opposing adjacent fighters ONLY
    const kRes = await executor.executePlayScheme(
      { gameId: state.gameId, cardId: 'killer' },
      { userId: 'p1', gameId: state.gameId, currentState: state, now },
    );
    expect(kRes.success).toBe(true);
    const kPending = kRes.gameState!.metadata.pendingEffects?.[0];
    expect(kPending?.type).toBe('TARGET_FIGHTER');
    expect([...(kPending?.targetFighterIds ?? [])].sort()).toEqual(['p2-hero', 'p2-sk0']);
    const kHit = await executor.executeResolvePendingEffect(
      { gameId: state.gameId, effectId: kPending!.id, fighterId: 'p2-sk0' },
      { userId: 'p1', gameId: state.gameId, currentState: kRes.gameState!, now },
    );
    expect(kHit.gameState!.fighters.find((f) => f.id === 'p2-sk0')!.health).toBe(6);

    // 2) Angel attacks Alice with Brooding (3 ATK vs 5 DEF) -> loses combat -> Alice takes 1 dmg from Brooding AND p1 draws 1 from Fallen Grace!
    const handBefore = kHit.gameState!.handZones.p1.cards.length;
    const atkA = await executor.executeAttack(
      { gameId: state.gameId, attackerId: 'p1-hero', targetId: 'p2-hero', cardId: 'brooding' },
      { userId: 'p1', gameId: state.gameId, currentState: kHit.gameState!, now },
    );
    const defA = await executor.executePlayDefense(
      { gameId: state.gameId, cardId: 'sdef1' },
      { userId: 'p2', gameId: state.gameId, currentState: atkA.gameState!, now },
    );
    const resA = await executor.executeResolveCombat(
      { gameId: state.gameId },
      { userId: 'p1', gameId: state.gameId, currentState: defA.gameState!, now },
    );
    expect(resA.success).toBe(true);
    expect(resA.gameState!.fighters.find((f) => f.id === 'p2-hero')!.health).toBe(12);
    // played brooding (-1) + drew 1 from Fallen Grace (+1) = handBefore
    expect(resA.gameState!.handZones.p1.cards.length).toBe(handBefore);

    // 3) Faith attacks Alice with The Rogue Slayer (3 ATK vs 5 DEF) -> loses combat -> BOTH Alice & Jabberwock take 1 dmg AND p1 draws 1 from Fallen Grace!
    const stateP1Turn: GameState = {
      ...resA.gameState!,
      currentTurnPlayerId: 'p1',
      phase: GamePhase.ACTION_MANEUVER,
      metadata: { ...resA.gameState!.metadata, actionsRemaining: 2 },
    };
    const atkF = await executor.executeAttack(
      { gameId: state.gameId, attackerId: 'p1-sk0', targetId: 'p2-hero', cardId: 'rogue' },
      { userId: 'p1', gameId: state.gameId, currentState: stateP1Turn, now },
    );
    const defF = await executor.executePlayDefense(
      { gameId: state.gameId, cardId: 'sdef2' },
      { userId: 'p2', gameId: state.gameId, currentState: atkF.gameState!, now },
    );
    const resF = await executor.executeResolveCombat(
      { gameId: state.gameId },
      { userId: 'p1', gameId: state.gameId, currentState: defF.gameState!, now },
    );
    expect(resF.success).toBe(true);
    expect(resF.gameState!.fighters.find((f) => f.id === 'p2-hero')!.health).toBe(11);
    expect(resF.gameState!.fighters.find((f) => f.id === 'p2-sk0')!.health).toBe(5);
    expect(resF.gameState!.handZones.p1.cards.map((c) => c.id)).toContain('d2');
  });

  it('Ancient Leshen: Wolf move=3, Harrying strike, Nature abounds, Planted feet, Primeval guardian, Primeval slam, Strength of the pack ongoing lifecycle, and Vanish into murder + serialize round-trip', async () => {
    const harrying = mkCard(
      'harrying',
      'Harrying strike',
      { cardType: CardType.VERSATILE, attackValue: 2, defenseValue: 2, boostValue: 2, bannerName: 'Wolf' },
      { during: "Add +2 to this card's value for each of your fighters adjacent to the opposing fighter." },
    );
    const nature = mkCard(
      'nature',
      'Nature abounds',
      { cardType: CardType.ATTACK, attackValue: 2, boostValue: 2, bannerName: 'Any' },
      { after: 'Draw 1 card for each of your fighters adjacent to the opposing fighter.' },
    );
    const planted = mkCard(
      'planted',
      'Planted feet',
      { cardType: CardType.VERSATILE, attackValue: 4, defenseValue: 4, boostValue: 3, bannerName: 'Any' },
      { after: "If your fighter hasn't left their space this turn, draw 1 card." },
    );
    const guardian = mkCard(
      'guardian',
      'Primeval guardian',
      { cardType: CardType.DEFENSE, attackValue: undefined, defenseValue: 5, boostValue: 2, bannerName: 'Leshen' },
      {
        during: "Your opponent discards the top card of their deck. Add its BOOST value to their card's value.",
        after: 'Move each Wolf up to 3 spaces.',
      },
    );
    const slam = mkCard(
      'slam',
      'Primeval slam',
      { cardType: CardType.ATTACK, attackValue: 4, boostValue: 3, bannerName: 'Leshen' },
      { after: "Summon a Wolf in the Leshen's zone. Then, move each Wolf up to 3 spaces." },
    );
    const pack = mkCard(
      'pack',
      'Strength of the pack',
      { cardType: CardType.SCHEME, attackValue: undefined, boostValue: 1, bannerName: 'Leshen', text: "Summon a Wolf in the Leshen's zone." },
      {
        fullText: "Summon a Wolf in the Leshen's zone.",
        ongoing: "At the start of your turn, the Leshen recovers 1 health.\nDiscard this card at the end of your turn if there are no Wolves in the Leshen's zone.",
      },
    );
    const vanish = mkCard(
      'vanish',
      'Vanish into murder',
      { cardType: CardType.SCHEME, attackValue: undefined, boostValue: 3, bannerName: 'Leshen', text: "Deal 1 damage to each opposing fighter in the Leshen's zone. Remove the Leshen from the board.\nAt the start of your next turn, place the Leshen in any space. Then, draw 1 card." },
      { fullText: "Deal 1 damage to each opposing fighter in the Leshen's zone. Remove the Leshen from the board.\nAt the start of your next turn, place the Leshen in any space. Then, draw 1 card." },
    );
    const oppAtk = mkCard('opp-atk', 'Basic Atk', { cardType: CardType.ATTACK, attackValue: 3, boostValue: 2, bannerName: 'Any' });
    const oppTop = mkCard('opp-top', 'High Boost', { cardType: CardType.ATTACK, attackValue: 2, boostValue: 4, bannerName: 'Any' });
    const p1Draws = Array.from({ length: 6 }, (_, i) => mkCard(`pd${i}`, `Draw ${i}`, { bannerName: 'Any' }));

    const leshen = fighter({ id: 'p1-hero', ownerId: 'p1', heroSlug: 'ancient-leshen', name: 'Ancient Leshen', health: 10, maxHealth: 13, movement: 1, position: { x: 1, y: 0 }, hasSidekick: true });
    const wolf1 = fighter({ id: 'p1-sk0', ownerId: 'p1', heroSlug: 'ancient-leshen', type: FighterType.MINION, name: 'Wolf', health: 1, maxHealth: 1, movement: 3, position: { x: 2, y: 1 } });
    const wolf2Dead = fighter({ id: 'p1-sk1', ownerId: 'p1', heroSlug: 'ancient-leshen', type: FighterType.MINION, name: 'Wolf', health: 0, maxHealth: 1, isDefeated: true, movement: 3, position: { x: -1, y: -1 } });
    const enemy = fighter({ id: 'p2-hero', ownerId: 'p2', heroSlug: 'angel', name: 'Angel', health: 30, maxHealth: 30, movement: 2, position: { x: 2, y: 0 } });

    const baseState = makeState([leshen, wolf1, wolf2Dead, enemy], { p1: [harrying, nature, planted, guardian, slam, pack, vanish], p2: [oppAtk] }, { p1: p1Draws, p2: [oppTop] });

    // Check Wolf movement = 3 vs Leshen movement = 1
    expect(getManeuverMovement(baseState, wolf1)).toBe(3);
    expect(getManeuverMovement(baseState, leshen)).toBe(1);

    // 1) Harrying strike by Wolf1 while BOTH Leshen (1,0) and Wolf1 (2,1) are adjacent to Angel (2,0) -> +2*2 = +4 -> 6 ATK
    const atkH = await executor.executeAttack(
      { gameId: baseState.gameId, attackerId: 'p1-sk0', targetId: 'p2-hero', cardId: 'harrying' },
      { userId: 'p1', gameId: baseState.gameId, currentState: baseState, now },
    );
    const resH = await executor.executeResolveCombat(
      { gameId: baseState.gameId },
      { userId: 'p2', gameId: baseState.gameId, currentState: atkH.gameState!, now },
    );
    expect(resH.gameState!.metadata.lastCombat?.finalAttack).toBe(6);

    // 2) Nature abounds (Leshen's FIRST attack this turn after Wolf attacked) -> NO +3 Heart of the Forest yet (official rule: "if it already attacked this turn"), so 2 ATK!
    const handBeforeNature = resH.gameState!.handZones.p1.cards.length;
    const atkN = await executor.executeAttack(
      { gameId: baseState.gameId, attackerId: 'p1-hero', targetId: 'p2-hero', cardId: 'nature' },
      { userId: 'p1', gameId: baseState.gameId, currentState: { ...resH.gameState!, metadata: { ...resH.gameState!.metadata, actionsRemaining: 2 } }, now },
    );
    const resN = await executor.executeResolveCombat(
      { gameId: baseState.gameId },
      { userId: 'p2', gameId: baseState.gameId, currentState: atkN.gameState!, now },
    );
    expect(resN.gameState!.metadata.lastCombat?.finalAttack).toBe(2);
    // played nature (-1) + drew 2 (+2) = +1
    expect(resN.gameState!.handZones.p1.cards.length).toBe(handBeforeNature + 1);

    // 3) Planted feet (Leshen's SECOND attack this turn): Heart of the Forest (+3 -> 4 + 3 = 7 ATK) AND Leshen hasn't moved -> draws 1 card!
    const handBeforePlanted = resN.gameState!.handZones.p1.cards.length;
    const atkP = await executor.executeAttack(
      { gameId: baseState.gameId, attackerId: 'p1-hero', targetId: 'p2-hero', cardId: 'planted' },
      { userId: 'p1', gameId: baseState.gameId, currentState: { ...resN.gameState!, metadata: { ...resN.gameState!.metadata, actionsRemaining: 2 } }, now },
    );
    const resP = await executor.executeResolveCombat(
      { gameId: baseState.gameId },
      { userId: 'p2', gameId: baseState.gameId, currentState: atkP.gameState!, now },
    );
    expect(resP.gameState!.metadata.lastCombat?.finalAttack).toBe(7);
    expect(resP.gameState!.metadata.lastCombat?.abilityAttackBonus).toBe(3);
    expect(resP.gameState!.handZones.p1.cards.length).toBe(handBeforePlanted);

    // 4) Primeval guardian (defense): Angel attacks with 3 ATK, Leshen defends with 5 DEF; Angel discards oppTop (BOOST 4 -> 3+4=7 ATK, deals 2 dmg to Leshen)
    const p2TurnState = makeState([leshen, wolf1, wolf2Dead, enemy], { p1: [guardian], p2: [oppAtk] }, { p1: p1Draws, p2: [oppTop] }, { actionsRemaining: 2 });
    const p2Turn: GameState = { ...p2TurnState, currentTurnPlayerId: 'p2' };
    const atkG = await executor.executeAttack(
      { gameId: p2Turn.gameId, attackerId: 'p2-hero', targetId: 'p1-hero', cardId: 'opp-atk' },
      { userId: 'p2', gameId: p2Turn.gameId, currentState: p2Turn, now },
    );
    const defG = await executor.executePlayDefense(
      { gameId: p2Turn.gameId, cardId: 'guardian' },
      { userId: 'p1', gameId: p2Turn.gameId, currentState: atkG.gameState!, now },
    );
    const resG = await executor.executeResolveCombat(
      { gameId: p2Turn.gameId },
      { userId: 'p2', gameId: p2Turn.gameId, currentState: defG.gameState!, now },
    );
    expect(resG.gameState!.discardPiles.p2.map((c) => c.id)).toContain('opp-top');
    // Move Wolf pending opened after combat; Leshen took 7 - 5 = 2 damage -> 8 HP
    expect(resG.gameState!.fighters.find((f) => f.id === 'p1-hero')!.health).toBe(8);

    // 5) Primeval slam: summons defeated wolf2 in Leshen's zone, THEN opens MOVE for BOTH wolf1 AND newly summoned wolf2!
    const slamState = makeState([leshen, wolf1, wolf2Dead, enemy], { p1: [slam], p2: [] });
    const atkS = await executor.executeAttack(
      { gameId: slamState.gameId, attackerId: 'p1-hero', targetId: 'p2-hero', cardId: 'slam' },
      { userId: 'p1', gameId: slamState.gameId, currentState: slamState, now },
    );
    const resS = await executor.executeResolveCombat(
      { gameId: slamState.gameId },
      { userId: 'p2', gameId: slamState.gameId, currentState: atkS.gameState!, now },
    );
    const summonPending = resS.gameState!.metadata.pendingEffects?.[0];
    expect(summonPending?.type).toBe('PLACE');
    expect(summonPending?.restoreFullHealth).toBe(true);
    const summoned = await executor.executeResolvePendingEffect(
      { gameId: slamState.gameId, effectId: summonPending!.id, fighterId: 'p1-sk1', x: 0, y: 0 },
      { userId: 'p1', gameId: slamState.gameId, currentState: resS.gameState!, now },
    );
    expect(summoned.success).toBe(true);
    const wolfMoves = summoned.gameState!.metadata.pendingEffects ?? [];
    expect(wolfMoves.length).toBe(2);
    expect(wolfMoves.map((p) => p.fighterIds?.[0]).sort()).toEqual(['p1-sk0', 'p1-sk1']);

    // 6) Strength of the pack: stays in ongoingSchemes, survives serialization round-trip, heals Leshen at turn start, and discards at turn end if no Wolf in Leshen's zone
    const packState = makeState([leshen, wolf1, wolf2Dead, enemy], { p1: [pack], p2: [] }, { p1: p1Draws }, { actionsRemaining: 1 });
    const playPack = await executor.executePlayScheme(
      { gameId: packState.gameId, cardId: 'pack' },
      { userId: 'p1', gameId: packState.gameId, currentState: packState, now },
    );
    expect(playPack.success).toBe(true);
    expect(playPack.gameState!.metadata.ongoingSchemes?.p1?.map((c) => c.id)).toContain('pack');
    expect(playPack.gameState!.discardPiles.p1.map((c) => c.id)).not.toContain('pack');
    // Round-trip serialization preserves ongoingSchemes
    const rtPack = deserializeGameState(serializeGameState(playPack.gameState!));
    expect(rtPack.metadata.ongoingSchemes?.p1?.map((c) => c.id)).toContain('pack');
    // Summon wolf2 into Leshen's zone (z1: (0,0)), completing p1's turn -> pack stays active because wolves are in z1!
    const placeWolf = await executor.executeResolvePendingEffect(
      { gameId: packState.gameId, effectId: rtPack.metadata.pendingEffects![0].id, fighterId: 'p1-sk1', x: 0, y: 0 },
      { userId: 'p1', gameId: packState.gameId, currentState: rtPack, now },
    );
    expect(placeWolf.success).toBe(true);
    expect(placeWolf.gameState!.currentTurnPlayerId).toBe('p2');
    expect(placeWolf.gameState!.metadata.ongoingSchemes?.p1?.map((c) => c.id)).toContain('pack');
    // End p2's turn -> start p1's turn -> Leshen heals 10 -> 11 HP!
    const p2Before = { ...placeWolf.gameState!, metadata: { ...placeWolf.gameState!.metadata, actionsRemaining: 1 } };
    const p2Done = await executor.executeBeginManeuver(
      { gameId: packState.gameId, expectedSequenceNumber: p2Before.sequenceNumber },
      { userId: 'p2', gameId: packState.gameId, currentState: p2Before, now },
    );
    const p2Man = await executor.executeManeuver(
      { gameId: packState.gameId, maneuverId: p2Done.gameState!.metadata.pendingManeuver!.id, moves: [] },
      { userId: 'p2', gameId: packState.gameId, currentState: p2Done.gameState!, now },
    );
    expect(p2Man.gameState!.currentTurnPlayerId).toBe('p1');
    expect(p2Man.gameState!.fighters.find((f) => f.id === 'p1-hero')!.health).toBe(11);
    // Now move both wolves out of z1 (to z2) and end p1's turn -> Strength of the pack is discarded!
    const noWolfInZone: GameState = {
      ...p2Man.gameState!,
      fighters: p2Man.gameState!.fighters.map((f) =>
        f.type === FighterType.MINION ? { ...f, position: { x: 4, y: f.id === 'p1-sk0' ? 0 : 1 } } : f,
      ),
      metadata: { ...p2Man.gameState!.metadata, actionsRemaining: 1 },
    };
    const p1End1 = await executor.executeBeginManeuver(
      { gameId: packState.gameId, expectedSequenceNumber: noWolfInZone.sequenceNumber },
      { userId: 'p1', gameId: packState.gameId, currentState: noWolfInZone, now },
    );
    const p1End2 = await executor.executeManeuver(
      { gameId: packState.gameId, maneuverId: p1End1.gameState!.metadata.pendingManeuver!.id, moves: [] },
      { userId: 'p1', gameId: packState.gameId, currentState: p1End1.gameState!, now },
    );
    expect(p1End2.gameState!.metadata.ongoingSchemes?.p1).toBeUndefined();
    expect(p1End2.gameState!.discardPiles.p1.map((c) => c.id)).toContain('pack');

    // 7) Vanish into murder: deals 1 dmg to Angel in Leshen's zone, removes Leshen from board, survives round-trip, returns Leshen at start of next turn + draws 1 card
    const vanishState = makeState([leshen, wolf1, enemy], { p1: [vanish], p2: [] }, { p1: p1Draws }, { actionsRemaining: 1 });
    const playVanish = await executor.executePlayScheme(
      { gameId: vanishState.gameId, cardId: 'vanish' },
      { userId: 'p1', gameId: vanishState.gameId, currentState: vanishState, now },
    );
    expect(playVanish.success).toBe(true);
    expect(playVanish.gameState!.fighters.find((f) => f.id === 'p2-hero')!.health).toBe(29);
    expect(playVanish.gameState!.fighters.find((f) => f.id === 'p1-hero')!.position).toEqual({ x: -1, y: -1 });
    expect(playVanish.gameState!.currentTurnPlayerId).toBe('p2');
    const rtVanish = deserializeGameState(serializeGameState(playVanish.gameState!));
    expect(rtVanish.metadata.vanishedReturnDraw?.['p1-hero']).toBe(1);
    // Advance p2's turn -> start p1's turn -> CHOOSE_SPACE return opens for Leshen!
    const p2VBefore = { ...rtVanish, metadata: { ...rtVanish.metadata, actionsRemaining: 1 } };
    const p2V1 = await executor.executeBeginManeuver(
      { gameId: vanishState.gameId, expectedSequenceNumber: p2VBefore.sequenceNumber },
      { userId: 'p2', gameId: vanishState.gameId, currentState: p2VBefore, now },
    );
    const p2V2 = await executor.executeManeuver(
      { gameId: vanishState.gameId, maneuverId: p2V1.gameState!.metadata.pendingManeuver!.id, moves: [] },
      { userId: 'p2', gameId: vanishState.gameId, currentState: p2V1.gameState!, now },
    );
    const returnPending = p2V2.gameState!.metadata.pendingEffects?.[0];
    expect(returnPending?.type).toBe('CHOOSE_SPACE');
    expect(returnPending?.fogChoice?.mode).toBe('return');
    expect(returnPending?.fogChoice?.drawAfterReturn).toBe(1);
    const handBeforeReturn = p2V2.gameState!.handZones.p1.cards.length;
    const returned = await executor.executeResolvePendingEffect(
      { gameId: vanishState.gameId, effectId: returnPending!.id, x: 5, y: 1 },
      { userId: 'p1', gameId: vanishState.gameId, currentState: p2V2.gameState!, now },
    );
    expect(returned.success).toBe(true);
    expect(returned.gameState!.fighters.find((f) => f.id === 'p1-hero')!.position).toEqual({ x: 5, y: 1 });
    expect(returned.gameState!.handZones.p1.cards.length).toBe(handBeforeReturn + 1);
  });
});
