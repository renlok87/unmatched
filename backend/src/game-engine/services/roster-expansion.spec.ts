import {
  GameStateService,
  deserializeGameState,
  serializeGameState,
} from '../../games/game-state.service';
import { HeroAbilityRegistry } from '../abilities/hero-ability-registry';
import { CardEffectExecutorService } from '../effects/card-effect-executor.service';
import { parseCardEffectTexts, type CardEffectTexts } from '../effects/effect-text-parser';
import { AdjacencyService } from '../engine/adjacency.service';
import { CombatResolverService } from '../engine/combat-resolver.service';
import { beowulfRage, damageFighter } from '../engine/fighter-damage';
import { basketSymbol } from '../engine/little-red-basket';
import { MovementService } from '../engine/movement.service';
import { ValueModifierService } from '../engine/value-modifier.service';
import { Card, CardType, Fighter, FighterType, GamePhase, GameState } from '../models';
import { AStarService, PathCacheService } from '../movement';
import { GameRulesValidator } from '../validators/game-rules.validator';
import { DeckManagementService } from './deck-management.service';
import { GameActionExecutorService } from './game-action-executor.service';

const metrics = {
  measureServiceDuration: async (_a, _b, run) => run(),
  measureValidation: async (_a, run) => run(),
  incrementGameAction: jest.fn(),
  incrementError: jest.fn(),
} as any;
const adjacency = new AdjacencyService();
const abilities = new HeroAbilityRegistry();
const decks = new DeckManagementService(abilities);
const values = new ValueModifierService();
const effects = new CardEffectExecutorService(values, metrics, adjacency, decks, abilities);
const rules = new GameRulesValidator(adjacency);
const stateService = new GameStateService({} as any, {} as any);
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

function card(id: string, name: string, stats: Partial<Card>, texts: CardEffectTexts = {}): Card {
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
    boostValue: 3,
    effects: parsed.effects,
    ...stats,
  };
}

function game(heroA: string, heroB: string, a: Card[], b: Card[] = []): GameState {
  const createFighter = (ownerId: string, heroSlug: string, x: number): Fighter => ({
    id: ownerId + '-hero',
    heroId: heroSlug,
    heroSlug,
    ownerId,
    type: FighterType.HERO,
    name: heroSlug === 'little-red' ? 'Little Red' : heroSlug,
    health: 12,
    maxHealth: 12,
    effects: [],
    position: { x, y: 0 },
    movement: 2,
    hasSidekick: false,
  });
  return {
    gameId: 'roster',
    sequenceNumber: 10,
    phase: GamePhase.ACTION_MANEUVER,
    currentTurnPlayerId: 'a',
    turnCount: 1,
    players: ['a', 'b'].map((userId) => ({
      userId,
      heroId: userId === 'a' ? heroA : heroB,
      fighterIds: [userId + '-hero'],
      health: 12,
      maxHealth: 12,
      isAlive: true,
    })),
    fighters: [createFighter('a', heroA, 0), createFighter('b', heroB, 1)],
    decks: { a: { cards: [], drawPile: [] }, b: { cards: [], drawPile: [] } },
    discardPiles: { a: [], b: [] },
    handZones: {
      a: { cards: a.map((c) => ({ ...c, isVisible: true })), maxSize: 7 },
      b: { cards: b.map((c) => ({ ...c, isVisible: true })), maxSize: 7 },
    },
    boardState: {
      width: 2,
      height: 1,
      cells: [
        [
          { x: 0, y: 0, type: 'normal' },
          { x: 1, y: 0, type: 'normal' },
        ],
      ],
      doors: {},
      fog: {},
      tokens: {},
    } as GameState['boardState'],
    metadata: { lastActionAt: new Date(0), lastActionBy: 'a', version: 1, actionsRemaining: 1 },
  };
}

const ctx = (state: GameState, userId: string) => ({
  gameId: 'roster',
  currentState: state,
  userId,
  now: new Date('2026-11-28T00:00:00.000Z'),
});

async function attack(state: GameState, cardId: string): Promise<GameState> {
  const result = await executor.executeAttack(
    {
      gameId: 'roster',
      attackerId: 'a-hero',
      targetId: 'b-hero',
      cardId,
    } as any,
    ctx(state, 'a'),
  );
  expect(result.success).toBe(true);
  return result.gameState!;
}

async function defend(state: GameState, cardId: string): Promise<GameState> {
  const result = await executor.executePlayDefense({ gameId: 'roster', cardId }, ctx(state, 'b'));
  expect(result.success).toBe(true);
  return result.gameState!;
}

async function resolve(state: GameState): Promise<GameState> {
  const result = await executor.executeResolveCombat({ gameId: 'roster' }, ctx(state, 'b'));
  expect(result.success).toBe(true);
  return result.gameState!;
}

describe('expansion roster combat rules', () => {
  const testForWeakness = () =>
    card('attack', 'Test For Weakness', {}, { after: 'RELENTLESS ASSAULT: 3 ATK' });

  it('opens Relentless Assault with its own defense window and no second action or discard', async () => {
    const guard = card('guard', 'Guard', { cardType: CardType.DEFENSE, defenseValue: 2 });
    const first = await resolve(
      await attack(game('achilles', 'enemy', [testForWeakness()], [guard]), 'attack'),
    );
    expect(first.phase).toBe(GamePhase.COMBAT);
    expect(first.metadata.actionsRemaining).toBe(0);
    expect(first.metadata.combatInfo).toMatchObject({
      bonusAttackName: 'Relentless Assault',
      bonusAttackBoost: 3,
      attackerId: 'a-hero',
      targetFighterId: 'b-hero',
      attackValue: 3,
    });
    expect(stateService.filterPrivateData(first, 'b').metadata.combatInfo?.attackValue).toBe(3);
    const reloaded = deserializeGameState(serializeGameState(first));
    const second = await resolve(await defend(reloaded, 'guard'));
    expect(second.metadata.lastCombat).toMatchObject({ finalAttack: 3, finalDefense: 2, n: 2 });
    expect(second.fighters.find((fighter) => fighter.id === 'b-hero')?.health).toBe(8);
    expect(second.discardPiles.a.map((c) => c.id)).toEqual(['attack']);
    expect(second.currentTurnPlayerId).toBe('b');
  });

  it('does not open a follow-up if Feint cancels the source', async () => {
    const feint = card(
      'feint',
      'Feint',
      { cardType: CardType.VERSATILE, defenseValue: 2 },
      { immediately: "Cancel all effects on your opponent's card." },
    );
    const start = game('achilles', 'enemy', [testForWeakness()], [feint]);
    const end = await resolve(await defend(await attack(start, 'attack'), 'feint'));
    expect(end.metadata.lastCombat?.attackerCardCancelled).toBe(true);
    expect(end.metadata.combatInfo).toBeUndefined();
  });

  it('grants Beowulf Rage for each damage packet and leaves Wiglaf unchanged', async () => {
    const doubleHit = card(
      'double',
      'Two Hits',
      { attackValue: 2 },
      { after: 'Deal 1 damage to the opposing fighter.' },
    );
    const start = game('enemy', 'beowulf', [doubleHit]);
    const end = await resolve(await attack(start, 'double'));
    const beowulf = end.fighters[1];
    expect(beowulf.health).toBe(9);
    expect(beowulfRage(beowulf)).toBe(3);
    expect(beowulfRage(damageFighter(beowulf, 1))).toBe(3);
    expect(damageFighter({ ...start.fighters[1], type: FighterType.MINION }, 1).effects).toEqual(
      [],
    );
  });

  it.each(['parsed', 'legacy'])(
    'offers Big Ears as a defense with a knife or wild basket (%s card)',
    async (encoding) => {
      const parsed = card(
        'ears',
        'What Big Ears You Have 🐺',
        { attackValue: 4, text: '⚔️ You may play this card as a defense card.' },
        { during: '⚔️ You may play this card as a defense card.' },
      );
      const ears = encoding === 'legacy' ? { ...parsed, effects: [] } : parsed;
      const strike = card('strike', 'Strike', { attackValue: 5 });
      const start = game('enemy', 'little-red', [strike], [ears]);
      const open = await attack(start, 'strike');
      expect(basketSymbol(open, 'b')).toBe('WILD');
      expect(stateService.filterPrivateData(open, 'b').handZones.b.cards[0]).toMatchObject({
        cardType: 'VERSATILE',
      });
      expect(stateService.filterPrivateData(open, 'a').handZones.b.cards[0].nameEn).toBe('Hidden');
      const end = await resolve(await defend(open, 'ears'));
      expect(end.metadata.lastCombat).toMatchObject({ finalDefense: 4, defenderDamage: 1 });
      expect(basketSymbol(end, 'b')).toBe('PELT');
      expect(
        rules.validateDefense(
          {
            ...open,
            discardPiles: { ...open.discardPiles, b: end.discardPiles.b },
          },
          'ears',
          'b',
        ).valid,
      ).toBe(false);
    },
  );

  it('locks the opposing card at zero when Big Eyes finds wolfsbane', async () => {
    const eyes = card(
      'eyes',
      'What Big Eyes You Have 🐺',
      { cardType: CardType.DEFENSE, defenseValue: 1 },
      {
        immediately:
          "Cancel all effects on your opponent's card. 🌹 Also ignore the value of your opponent's card.",
      },
    );
    const strike = card(
      'strike',
      'Strike',
      { attackValue: 4 },
      { during: 'The value of this card is 6 instead.' },
    );
    const marker = card('marker', 'Once Upon a Time 🌹', {});
    const start = {
      ...game('enemy', 'little-red', [strike], [eyes]),
      discardPiles: { a: [], b: [marker] },
    };
    const end = await resolve(await defend(await attack(start, 'strike'), 'eyes'));
    expect(end.metadata.lastCombat).toMatchObject({
      attackerCardCancelled: true,
      finalAttack: 0,
      finalDefense: 1,
      defenderDamage: 0,
    });
  });

  it('uses only one Wild branch and hides its choice details from the opponent', async () => {
    const path = card(
      'path',
      'Never Leave the Path 🐺',
      { cardType: CardType.SCHEME },
      {
        fullText:
          "🐺 Place Little Red in any space. Gain 1 action. ⚔️ Deal 2 damage to each opposing fighter in Little Red's zone. 🌹 Draw 3 cards.",
      },
    );
    const base = game('little-red', 'enemy', [path]);
    const drawPile = [1, 2, 3, 4].map((i) => card(`draw-${i}`, 'Draw Card', {}));
    const start = { ...base, decks: { ...base.decks, a: { cards: drawPile, drawPile } } };
    const result = await executor.executePlayScheme(
      { gameId: 'roster', cardId: 'path' },
      ctx(start, 'a'),
    );
    expect(result.success).toBe(true);
    const pending = result.gameState!.metadata.pendingEffects![0];
    const owner = stateService.filterPrivateData(result.gameState!, 'a').metadata
      .pendingEffects![0];
    const viewer = stateService.filterPrivateData(result.gameState!, 'b').metadata
      .pendingEffects![0];
    expect(pending.type).toBe('CHOOSE_ONE');
    expect(owner.options).toHaveLength(3);
    expect(owner.optionEffects).toBeUndefined();
    expect(viewer.options).toBeUndefined();
    expect(basketSymbol(result.gameState!, 'a')).toBe('WILD');
    expect(result.gameState!.fighters[1].health).toBe(12);
    const chosen = await executor.executeResolvePendingEffect(
      {
        gameId: 'roster',
        effectId: pending.id,
        optionIndex: 2,
      },
      ctx(result.gameState!, 'a'),
    );
    expect(chosen.success).toBe(true);
    expect(chosen.gameState!.handZones.a.cards).toHaveLength(3);
    expect(chosen.gameState!.metadata.pendingEffects ?? []).toHaveLength(0);
    expect(chosen.gameState!.fighters[1].health).toBe(12);
    expect(chosen.gameState!.currentTurnPlayerId).toBe('b');
    expect(basketSymbol(chosen.gameState!, 'a')).toBe('PELT');
  });
});
