import {
  GameStateService,
  deserializeGameState,
  serializeGameState,
} from '../../games/game-state.service';
import { canonicalStateHash } from '../../games/replay/replay-format';
import { HeroAbilityRegistry } from '../abilities/hero-ability-registry';
import { ABILITY_CONFIGS } from '../abilities/ability-config';
import { GenericHeroAbilityHandler } from '../abilities/generic-hero-ability.handler';
import { CardEffectExecutorService } from '../effects/card-effect-executor.service';
import { parseCardEffectTexts, type CardEffectTexts } from '../effects/effect-text-parser';
import { AdjacencyService } from '../engine/adjacency.service';
import { CombatResolverService } from '../engine/combat-resolver.service';
import { beowulfRage, damageFighter } from '../engine/fighter-damage';
import { basketSymbol } from '../engine/little-red-basket';
import { MovementService } from '../engine/movement.service';
import { ValueModifierService } from '../engine/value-modifier.service';
import { Card, CardType, EffectTiming, EffectType, Fighter, FighterType, GamePhase, GameState } from '../models';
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
abilities.registerExtended(new GenericHeroAbilityHandler(
  ABILITY_CONFIGS.find(config => config.heroId === 'achilles')!,
  { deck: decks, zone: adjacency },
));
for (const heroId of ['robin-hood', 'bloody-mary']) {
  abilities.registerExtended(new GenericHeroAbilityHandler(
    ABILITY_CONFIGS.find(config => config.heroId === heroId)!,
    { deck: decks, zone: adjacency },
  ));
}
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

function patroclus(state: GameState, health: number): Fighter {
  return {
    ...state.fighters[0],
    id: 'a-patroclus',
    name: 'Patroclus',
    heroSlug: 'patroclus',
    type: FighterType.MINION,
    health,
    isDefeated: health === 0,
  };
}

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

describe('Robin Hood and Bloody Mary', () => {
  async function scheme(state: GameState, cardId: string): Promise<GameState> {
    const action = await executor.executePlayScheme({ gameId: 'roster', cardId }, ctx(state, 'a'));
    expect(action.success).toBe(true);
    return action.gameState!;
  }

  it('counts two spent schemes before Speak Three Times even when one refunded an action', async () => {
    const bonus = card('bonus', 'Bonus', { cardType: CardType.SCHEME }, { fullText: 'Gain 1 action.' });
    const quiet = card('quiet', 'Quiet', { cardType: CardType.SCHEME });
    const speak = card('speak', 'Speak Three Times', { attackValue: 3 }, {
      during: "If this is your third action this turn, this card's value is 7 instead.",
    });
    const base = game('bloody-mary', 'medusa', [bonus, quiet, speak]);
    const first = await scheme({ ...base, metadata: { ...base.metadata, actionsRemaining: 2 } }, 'bonus');
    expect(first.metadata).toMatchObject({ actionsRemaining: 2, actionsTakenThisTurn: 1 });
    const second = await scheme(first, 'quiet');
    const saved = deserializeGameState(serializeGameState(second));
    expect(saved.metadata).toMatchObject({ actionsRemaining: 1, actionsTakenThisTurn: 2 });
    const end = await resolve(await attack(saved, 'speak'));
    expect(end.metadata.lastCombat).toMatchObject({ finalAttack: 7, defenderDamage: 7 });
    expect(end.metadata.actionsTakenThisTurn).toBeUndefined();
  });

  it('opens Bloody Reprise at the printed defense value with a new defense window', async () => {
    const requiem = card('requiem', 'Bloody Requiem', {}, {
      after: "BLOODY REPRISE: 0 ATK | If your opponent played a card against BLOODY REQUIEM, this attack's value is that card's printed value.",
    });
    const guard = card('guard', 'Guard', { cardType: CardType.DEFENSE, defenseValue: 4 }, {
      during: "The value of this card is 1 instead.",
    });
    const base = game('bloody-mary', 'medusa', [requiem], [guard]);
    const second = await resolve(await defend(await attack(base, 'requiem'), 'guard'));
    expect(second.metadata.lastCombat).toMatchObject({ finalAttack: 3, finalDefense: 1 });
    expect(second.metadata.combatInfo).toMatchObject({ bonusAttackName: 'Bloody Reprise', attackValue: 4 });
    expect(second.metadata.combatInfo?.defenderCardId).toBeUndefined();
    const end = await resolve(second);
    expect(end.metadata.lastCombat).toMatchObject({ finalAttack: 4, defenderDamage: 4 });
    expect(end.discardPiles.a.map(c => c.id)).toEqual(['requiem']);
  });

  it('uses the final values after the Broken Glass choice to trigger its aftermath', async () => {
    const glass = card('glass', 'Broken Glass', { cardType: CardType.VERSATILE, attackValue: 4 }, {
      during: 'You may increase or decrease the value of this card by 1.',
      after: "If the value of this card matches your opponent's card, draw 1 card and the opposing fighter takes 2 damage.",
    });
    const guard = card('guard', 'Guard', { cardType: CardType.DEFENSE, defenseValue: 3 });
    const draw = card('draw', 'Drawn card', {});
    const base = game('bloody-mary', 'medusa', [glass], [guard]);
    const waiting = await resolve(await defend(await attack({
      ...base, decks: { ...base.decks, a: { cards: [draw], drawPile: [draw] } },
    }, 'glass'), 'guard'));
    const pick = waiting.metadata.pendingEffects![0];
    expect(pick).toMatchObject({ playerId: 'a', type: 'CHOOSE_ONE', optional: true });
    const result = await executor.executeResolvePendingEffect({
      gameId: 'roster', effectId: pick.id, optionIndex: 1,
    }, ctx(waiting, 'a'));
    expect(result.success).toBe(true);
    expect(result.gameState!.metadata.lastCombat).toMatchObject({ finalAttack: 3, finalDefense: 3, defenderDamage: 0 });
    expect(result.gameState!.fighters[1].health).toBe(10);
    expect(result.gameState!.handZones.a.cards.map(c => c.id)).toEqual(['draw']);
  });

  it('takes the attack card’s printed value for Mirror Image before combat modifiers', async () => {
    const mirror = card('mirror', 'Mirror Image', { cardType: CardType.DEFENSE, defenseValue: 0 }, {
      during: "The value of this card is equal to the printed value of your opponent's card.",
    });
    const strike = card('strike', 'Strike', { attackValue: 4 }, {
      during: "The value of this card is 1 instead.",
    });
    const end = await resolve(await defend(await attack(game('medusa', 'bloody-mary', [strike], [mirror]),
      'strike'), 'mirror'));
    expect(end.metadata.lastCombat).toMatchObject({ finalAttack: 1, finalDefense: 4, defenderDamage: 0 });
  });

  it('gives Highway Robbery to an Outlaw and ignores a committed defense value', async () => {
    const robbery = card('robbery', 'Highway Robbery', { bannerName: 'Outlaw', attackValue: 2 }, {
      immediately: "Cancel all effects on your opponent's card and ignore its defense value.",
    });
    const guard = card('guard', 'Guard', { cardType: CardType.DEFENSE, defenseValue: 4 }, {
      after: 'Draw 1 card.',
    });
    const base = game('robin-hood', 'medusa', [robbery], [guard]);
    const state: GameState = {
      ...base,
      fighters: [
        { ...base.fighters[0], position: { x: 1, y: 1 } },
        base.fighters[1],
        { ...base.fighters[0], id: 'outlaw', type: FighterType.MINION, name: 'Outlaws', health: 1, maxHealth: 1 },
      ],
      boardState: { ...base.boardState, height: 2, cells: [...base.boardState.cells, [
        { x: 0, y: 1, type: 'normal' },
        { x: 1, y: 1, type: 'normal' },
      ]] },
    };
    const dto = { gameId: 'roster', attackerId: 'a-hero', targetId: 'b-hero', cardId: robbery.id };
    expect((await executor.executeAttack(dto, ctx(state, 'a'))).success).toBe(false);
    const open = await executor.executeAttack({ ...dto, attackerId: 'outlaw' }, ctx(state, 'a'));
    expect(open.success).toBe(true);
    const pending = await resolve(await defend(open.gameState!, guard.id));
    const choice = pending.metadata.pendingEffects![0];
    expect(choice).toMatchObject({ type: 'MOVE', playerId: 'a', optional: true, fighterIds: ['outlaw'] });
    const end = await executor.executeDeclinePendingEffect({ gameId: 'roster', effectId: choice.id }, ctx(pending, 'a'));
    expect(end.gameState!.metadata.lastCombat).toMatchObject({ finalAttack: 2, finalDefense: 0, defenderDamage: 2,
      defenderCardCancelled: true });
  });

  it('draws for Snark when its actual combat fighter is adjacent', async () => {
    const snark = card('snark', 'Snark', { cardType: CardType.VERSATILE }, {
      after: 'If your fighter is adjacent to the opposing fighter, draw 1 card.',
    });
    const guard = card('guard', 'Guard', { cardType: CardType.DEFENSE, defenseValue: 3 });
    const drawn = card('drawn', 'Deck top', {});
    const base = game('robin-hood', 'medusa', [snark], [guard]);
    const state = { ...base, decks: { ...base.decks, a: { cards: [], drawPile: [drawn] } } };
    const end = await resolve(await defend(await attack(state, snark.id), guard.id));
    expect(end.handZones.a.cards.map(candidate => candidate.id)).toEqual([drawn.id]);
  });

  it.each([true, false])('lets the opposing player discard exactly the selected card (%s)', async (discard) => {
    const stolen = card('stolen', 'Stolen Memories', { cardType: CardType.SCHEME }, {
      fullText: "Look at an opponent's hand and choose a card. Your opponent may discard it. If they don't, their hero takes damage equal to its BOOST value.",
    });
    const keep = card('keep', 'Other card', { boostValue: 2 });
    const chosen = card('chosen', 'Chosen card', { boostValue: 3 });
    const waiting = await scheme(game('bloody-mary', 'medusa', [stolen], [keep, chosen]), 'stolen');
    const pick = waiting.metadata.pendingEffects![0];
    const result = await executor.executeResolvePendingEffect({
      gameId: 'roster', effectId: pick.id, cardIds: ['chosen'],
    }, ctx(waiting, 'a'));
    expect(result.success).toBe(true);
    const saved = deserializeGameState(serializeGameState(result.gameState!));
    const reply = saved.metadata.pendingEffects![0];
    expect(reply).toMatchObject({ playerId: 'b', optional: true, revealedCards: [{ id: 'chosen' }] });
    const bad = await executor.executeResolvePendingEffect({
      gameId: 'roster', effectId: reply.id, cardIds: ['keep'],
    }, ctx(saved, 'b'));
    expect(bad.success).toBe(false);
    const end = discard ? await executor.executeResolvePendingEffect({
      gameId: 'roster', effectId: reply.id, cardIds: ['chosen'],
    }, ctx(saved, 'b')) : await executor.executeDeclinePendingEffect({
      gameId: 'roster', effectId: reply.id,
    }, ctx(saved, 'b'));
    expect(end.success).toBe(true);
    expect(end.gameState!.fighters[1].health).toBe(discard ? 12 : 9);
    expect(end.gameState!.discardPiles.b.map(c => c.id)).toEqual(discard ? ['chosen'] : []);
    expect(end.gameState!.currentTurnPlayerId).toBe('b');
  });

  it.each([true, false])('draws the extra Steal From the Rich card only if the opponent declines (%s)', async (discard) => {
    const steal = card('steal', 'Steal From the Rich', { cardType: CardType.SCHEME }, {
      fullText: 'Draw 1 card, then choose an opponent. They may choose to discard 1 card. If they do not, draw 1 more card.',
    });
    const base = game('robin-hood', 'medusa', [steal], [card('guard', 'Guard', {})]);
    const known = [card('one', 'One', {}), card('two', 'Two', {})];
    const waiting = await scheme({ ...base, decks: { ...base.decks, a: { cards: known, drawPile: known } } }, 'steal');
    const pending = waiting.metadata.pendingEffects![0];
    expect(pending).toMatchObject({ playerId: 'b', type: 'DISCARD_CARDS', optional: true });
    const end = discard ? await executor.executeResolvePendingEffect({
      gameId: 'roster', effectId: pending.id, cardIds: ['guard'],
    }, ctx(waiting, 'b')) : await executor.executeDeclinePendingEffect({
      gameId: 'roster', effectId: pending.id,
    }, ctx(waiting, 'b'));
    expect(end.success).toBe(true);
    expect(end.gameState!.handZones.a.cards.map(c => c.id)).toEqual(discard ? ['one'] : ['one', 'two']);
    expect(end.gameState!.handZones.b.cards.map(c => c.id)).toEqual(discard ? [] : ['guard']);
  });
});

describe('expansion roster combat rules', () => {
  const testForWeakness = () =>
    card('attack', 'Test For Weakness', {}, { after: 'RELENTLESS ASSAULT: 3 ATK' });

  it('places the resolved attack above cards discarded during its after-combat effects', async () => {
    const strike = card('strike', 'Once Upon a Time 🌹', {});
    const discarded = card('knife', 'The Wolf’s Skin ⚔️', {});
    const claw = card('claw', 'Clutching Claws', { cardType: CardType.DEFENSE, defenseValue: 3 }, {
      after: 'Your opponent discards 1 card.',
    });
    const paused = await resolve(await defend(await attack(
      game('little-red', 'medusa', [strike, discarded], [claw]), 'strike',
    ), 'claw'));
    const choice = paused.metadata.pendingEffects![0];
    expect(choice.type).toBe('DISCARD_CARDS');
    const result = await executor.executeResolvePendingEffect({
      gameId: 'roster', effectId: choice.id, cardIds: ['knife'],
    }, ctx(paused, 'a'));
    expect(result.success).toBe(true);
    expect(result.gameState!.discardPiles.a.map(({ id }) => id)).toEqual(['knife', 'strike']);
    expect(basketSymbol(result.gameState!, 'a')).toBe('WOLFSBANE');
    const wire = serializeGameState(result.gameState!);
    const legacy = { ...wire, m: { ...wire.m, lcr: { ...wire.m.lcr!, attackerBoostCardIds: undefined } } };
    expect(canonicalStateHash(wire)).toBe(canonicalStateHash(legacy));
  });

  it.each(['parsed', 'saved'])('ignores the final attack value including Grief of Achilles (%s card)', async (format) => {
    const eyes = card('eyes', 'What Big Eyes You Have 🐺', { cardType: CardType.VERSATILE, defenseValue: 1 }, {
      immediately: "Cancel all effects on your opponent's card. 🌹 Also ignore the value of your opponent's card.",
    });
    const defense: Card = format === 'saved' ? {
      ...eyes,
      effects: eyes.effects?.map(effect => effect.opposingCardValue === 'ignore'
        ? { ...effect, opposingCardValue: 'zero' }
        : effect),
    } : eyes;
    const base = game('achilles', 'little-red', [card('strike', 'Wily Fighting', { attackValue: 3 })], [defense]);
    const start = { ...base, fighters: [...base.fighters, patroclus(base, 0)] };
    const end = await resolve(await defend(await attack(start, 'strike'), 'eyes'));
    expect(end.metadata.lastCombat).toMatchObject({ finalAttack: 0, finalDefense: 1, defenderDamage: 0 });
  });

  it('lets Beowulf spend Rage and BOOST the uncancellable Ancient Heirloom against Big Eyes', async () => {
    const heirloom = card('heirloom', 'The Ancient Heirloom', {
      text: "This card's effects cannot be canceled.",
    }, {
      during: "You may spend 2 Rage to make this card's value 5 instead. You may spend 1 Rage to BOOST this card. (You may do both.)",
    });
    const eyes = card('eyes', 'What Big Eyes You Have 🐺', { cardType: CardType.VERSATILE, defenseValue: 1 }, {
      immediately: "Cancel all effects on your opponent's card. 🌹 Also ignore the value of your opponent's card.",
    });
    const base = game('beowulf', 'little-red', [heirloom, card('boost', 'Boost Card', {})], [eyes]);
    const start = {
      ...base,
      fighters: [{
        ...base.fighters[0], effects: [{ type: 'rage', duration: 'permanent' as const, value: 3 }],
      }, base.fighters[1]],
    };
    const paused = await resolve(await defend(await attack(start, 'heirloom'), 'eyes'));
    const valueChoice = paused.metadata.pendingEffects![0];
    expect(valueChoice.type).toBe('CHOOSE_ONE');
    const value = await executor.executeResolvePendingEffect({
      gameId: 'roster', effectId: valueChoice.id, optionIndex: 0,
    }, ctx(paused, 'a'));
    expect(value.success).toBe(true);
    const boostChoice = value.gameState!.metadata.pendingEffects![0];
    expect(boostChoice.type).toBe('BOOST_CHOICE');
    const result = await executor.executeResolvePendingEffect({
      gameId: 'roster', effectId: boostChoice.id, cardIds: ['boost'],
    }, ctx(value.gameState!, 'a'));
    expect(result.success).toBe(true);
    expect(beowulfRage(result.gameState!.fighters[0])).toBe(0);
    expect(result.gameState!.metadata.lastCombat).toMatchObject({
      attackerCardCancelled: false, finalAttack: 0, defenderDamage: 0, attackerBoostCardIds: ['boost'],
    });
  });

  it.each(['return', 'decline'])('uses the decision clock when a %s choice opens a bonus attack', async (decision) => {
    const hands = card('hands', 'What Large Hands You Have 🐺', { cardType: CardType.VERSATILE, defenseValue: 2 }, {
      after: 'You may return this card to your hand. 🌹 Instead, you may return the top card of your discard pile to your hand.',
    });
    const paused = await resolve(await defend(await attack(
      game('achilles', 'little-red', [testForWeakness()], [hands]), 'attack',
    ), 'hands'));
    const saved = deserializeGameState(serializeGameState(paused));
    const pending = saved.metadata.pendingEffects![0];
    expect(pending.type).toBe('REVEALED_CARD_CHOICE');
    const choice = { gameId: 'roster', effectId: pending.id };
    const context = { ...ctx(saved, 'b'), now: new Date('2026-11-28T00:00:10.000Z') };
    const result = decision === 'return'
      ? await executor.executeResolvePendingEffect({ ...choice, cardIds: ['hands'] }, context)
      : await executor.executeDeclinePendingEffect(choice, context);
    expect(result.success).toBe(true);
    const combat = result.gameState!.metadata.combatInfo!;
    expect(combat.bonusAttackName).toBe('Relentless Assault');
    expect(combat.startedAt).toEqual(context.now);
    expect(result.gameState!.discardPiles.b.map(({ id }) => id)).toEqual(decision === 'return' ? [] : ['hands']);
  });

  it('resolves Patroclus’s exhaustion defeat before the next exhausted draw can end the game', async () => {
    const cards = [card('first', 'First Card', {}), card('second', 'Second Card', {})];
    const extra = card('third', 'Last Draw', {});
    const base = game('achilles', 'enemy', cards);
    const start = {
      ...base,
      fighters: [{ ...base.fighters[0], health: 3 }, base.fighters[1], patroclus(base, 2)],
      decks: { ...base.decks, a: { drawPile: [extra], cards: [extra] } },
    };
    const end = await decks.drawCards(start, 'a', 3);
    expect(end.phase).toBe(GamePhase.GAME_OVER);
    expect(end.fighters.find(fighter => fighter.id === 'a-patroclus')?.isDefeated).toBe(true);
    expect(end.handZones.a.cards).toHaveLength(1);
    expect(end.discardPiles.a).toHaveLength(2);
    expect([...end.handZones.a.cards, ...end.discardPiles.a].map(({ id }) => id).sort()).toEqual(['first', 'second', 'third']);
  });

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
