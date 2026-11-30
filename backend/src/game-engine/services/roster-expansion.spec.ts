import {
  GameStateService,
  deserializeGameState,
  serializeGameState,
} from '../../games/game-state.service';
import { canonicalStateHash } from '../../games/replay/replay-format';
import { HeroAbilityRegistry } from '../abilities/hero-ability-registry';
import { ABILITY_CONFIGS } from '../abilities/ability-config';
import { getManeuverMovement } from '../abilities/ability-rules';
import { GenericHeroAbilityHandler } from '../abilities/generic-hero-ability.handler';
import { CardEffectExecutorService } from '../effects/card-effect-executor.service';
import { specialRosterEffects } from '../effects/special-roster-effects';
import { parseCardEffectTexts, type CardEffectTexts } from '../effects/effect-text-parser';
import { AdjacencyService } from '../engine/adjacency.service';
import { CombatResolverService } from '../engine/combat-resolver.service';
import { beowulfRage, damageFighter } from '../engine/fighter-damage';
import { basketSymbol } from '../engine/little-red-basket';
import { MovementService } from '../engine/movement.service';
import { fogPending, fogChoiceCells } from '../engine/invisible-man';
import { HYDE, JEKYLL, openJekyllTurnChoice } from '../engine/jekyll-hyde';
import { openGenieTurnChoice } from '../engine/genie';
import { openHamletTurnChoice } from '../engine/hamlet';
import { applyTerminalState } from '../engine/terminal-state';
import { addToCauldron, offerSistersSpell } from '../engine/sisters';
import { addToShakespeareLine, flushShakespeareLine, shakespeareLine, setShakespeareLine } from '../engine/shakespeare';
import { discardGlamour, startTitaniaTurn } from '../engine/titania';
import { endExpansionTurn, startExpansionTurn } from '../engine/expansion-abilities';
import { expansionCounter } from '../engine/expansion-counters';
import { openWukongTurnChoice } from '../engine/wukong';
import { canonicalPath, computeReach } from '../movement/canonical-path';
import { ValueModifierService } from '../engine/value-modifier.service';
import { Card, CardType, EffectTiming, EffectType, Fighter, FighterType, GamePhase, GameState } from '../models';
import { AStarService, PathCacheService } from '../movement';
import { GameRulesValidator } from '../validators/game-rules.validator';
import { DeckManagementService } from './deck-management.service';
import { GameActionExecutorService } from './game-action-executor.service';
import { AiDecisionService } from './ai-decision.service';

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
for (const heroId of ['robin-hood', 'bloody-mary', 'tomoe-gozen', 'annie-christmas']) {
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

describe('Legends and Tales turn choices', () => {
  it('persists Blackbeard’s choice, spends a doubloon once and spends one for combat damage only', async () => {
    const offered = startExpansionTurn(game('blackbeard', 'chupacabra', []));
    const saved = deserializeGameState(serializeGameState(offered));
    const pendingId = saved.metadata.pendingEffects?.[0].id!;
    const answer = { gameId: saved.gameId, effectId: pendingId, optionIndex: 1 };
    expect(saved.metadata.lastExpansionAbility).toBeUndefined();
    const kept = await executor.executeResolvePendingEffect({ ...answer, optionIndex: 0 }, ctx(saved, 'a'));
    expect(kept.success).toBe(true);
    expect(kept.gameState?.metadata.lastExpansionAbility).toBeUndefined();
    const wrongOwner = await executor.executeResolvePendingEffect(answer, ctx(saved, 'b'));
    expect(wrongOwner.success).toBe(false);
    const paid = await executor.executeResolvePendingEffect(answer, ctx(saved, 'a'));
    expect(paid.success).toBe(true);
    const state = paid.gameState!;
    expect(state.metadata.actionsRemaining).toBe(2);
    expect(expansionCounter(state.fighters[0], 'doubloons')).toBe(1);
    const restored = deserializeGameState(serializeGameState(state));
    expect(stateService.filterPrivateData(restored, 'b').metadata.lastExpansionAbility).toEqual({
      heroSlug: 'blackbeard', playerId: 'a', sequenceNumber: state.sequenceNumber,
    });
    const duplicate = await executor.executeResolvePendingEffect(answer, ctx(state, 'a'));
    expect(duplicate.success).toBe(false);
    const scratched = damageFighter(state.fighters[0], 1);
    expect(expansionCounter(scratched, 'doubloons')).toBe(1);
    expect(expansionCounter(damageFighter(scratched, 3, true), 'doubloons')).toBe(0);
  });

  it('Tesla starts at one coil, charges at turn end and can only move the damaged opponent', () => {
    const state = game('nikola-tesla', 'golden-bat', []);
    expect(startExpansionTurn(state)).toBe(state);
    const charged = endExpansionTurn(state);
    expect(expansionCounter(charged.fighters[0], 'teslaCoils')).toBe(2);
    const overflow = startExpansionTurn(charged);
    expect(overflow.fighters[1].health).toBe(11);
    expect(overflow.metadata.pendingEffects).toEqual([expect.objectContaining({
      type: 'MOVE', playerId: 'a', targetsOpponent: true, fighterIds: ['b-hero'], value: 1,
    })]);
  });

  it('restores Pandora’s open box and keeps the preview and future draws private', async () => {
    const base = game('pandora', 'loki', []);
    const offered = startExpansionTurn({ ...base, metadata: { ...base.metadata,
      pandoraBoxes: { a: { revealed: [], remaining: ['hope', 'misfortune', 'toil', 'greed'] } },
    } });
    expect(offered.metadata.lastExpansionAbility).toBeUndefined();
    const opening = offered.metadata.pendingEffects![0];
    const answer = { gameId: offered.gameId, effectId: opening.id, optionIndex: 0 };
    expect((await executor.executeResolvePendingEffect(answer, ctx(offered, 'b'))).success).toBe(false);
    const opened = (await executor.executeResolvePendingEffect(answer, ctx(offered, 'a'))).gameState!;
    const restored = deserializeGameState(serializeGameState(opened));
    const next = restored.metadata.pendingEffects![0];
    expect(next.pandoraChoice).toBe('REVEAL_OR_STOP');
    expect(stateService.filterPrivateData(restored, 'a').metadata.pendingEffects![0].options![1].label).toContain('Несчастье');
    const opponent = stateService.filterPrivateData(restored, 'b').metadata;
    expect(opponent.pendingEffects![0].options).toBeUndefined();
    expect(opponent.pandoraBoxes).toBeUndefined();
    expect(opponent.lastExpansionAbility).toEqual({
      heroSlug: 'pandora', playerId: 'a', sequenceNumber: restored.sequenceNumber,
    });
    const continued = await executor.executeResolvePendingEffect(
      { ...answer, effectId: next.id, optionIndex: 1 }, ctx(restored, 'a'));
    expect(continued.success).toBe(true);
    expect(continued.gameState?.sequenceNumber).toBe(restored.sequenceNumber + 1);
    expect(continued.gameState?.metadata.lastExpansionAbility).toEqual(opponent.lastExpansionAbility);
    expect((await executor.executeResolvePendingEffect(answer, ctx(restored, 'a'))).success).toBe(false);
  });

  it('routes a played Trick to the other hand and rejects it as a maneuver boost', async () => {
    const trick = card('trick', "Trick: Svadilfari's Lure", { cardType: CardType.SCHEME, bannerName: 'Any' });
    const base = game('loki', 'pandora', [trick]);
    const start = { ...base, decks: { ...base.decks, a: { cards: [trick], drawPile: [] } } };
    const played = (await executor.executePlayScheme({ gameId: 'roster', cardId: trick.id }, ctx(start, 'a'))).gameState!;
    expect(played.handZones.b.cards.map(item => item.id)).toEqual([trick.id]);
    expect(played.discardPiles.a).toHaveLength(0);
    const ready: GameState = { ...played, currentTurnPlayerId: 'b', phase: GamePhase.ACTION_MANEUVER,
      metadata: { ...played.metadata, pendingEffects: [], actionsRemaining: 2 } };
    const began = (await executor.executeBeginManeuver({ gameId: 'roster', expectedSequenceNumber: ready.sequenceNumber },
      ctx(ready, 'b'))).gameState!;
    const invalid = await executor.executeManeuver({ gameId: 'roster',
      maneuverId: began.metadata.pendingManeuver!.id, boostCardId: trick.id }, ctx(began, 'b'));
    expect(invalid.success).toBe(false);
  });

  it.each([
    { index: 1, destination: 'hand' },
    { index: 2, destination: 'deck' },
  ])('returns a discarded Trick to Loki’s $destination, including from an older save', async ({ index, destination }) => {
    const trick = card('trick', "TRICK: SINDRI'S BET", {});
    const top = card('top', 'Top card', {});
    const base = game('loki', 'chupacabra', [], [trick]);
    const start: GameState = {
      ...base,
      decks: { ...base.decks, a: { cards: [trick, top], drawPile: [top], topCard: top } },
    };
    expect(getManeuverMovement(start, start.fighters[0])).toBe(3);
    const discarded = await decks.discardCard(start, 'b', trick.id);
    expect(getManeuverMovement(discarded, discarded.fighters[0])).toBe(2);
    const choice = discarded.metadata.pendingEffects![0];
    const destinations = [{ index: 1, label: 'В руку' }, { index: 2, label: 'Наверх колоды' }];
    expect(choice.options).toEqual(destinations);

    const saved = deserializeGameState(serializeGameState({
      ...discarded, metadata: { ...discarded.metadata,
        pendingEffects: [{ ...choice, options: [{ index: 0, label: 'В сброс' }, ...destinations] }],
      },
    }));
    expect(stateService.filterPrivateData(saved, 'a').metadata.pendingEffects![0].options).toEqual(destinations);
    expect(stateService.filterPrivateData(saved, 'b').metadata.pendingEffects![0].options).toBeUndefined();

    const request = { gameId: saved.gameId, effectId: choice.id };
    expect((await executor.executeResolvePendingEffect({ ...request, optionIndex: 0 }, ctx(saved, 'a'))).success).toBe(false);
    expect((await executor.executeResolvePendingEffect({ ...request, optionIndex: index }, ctx(saved, 'b'))).success).toBe(false);
    const resolved = await executor.executeResolvePendingEffect({ ...request, optionIndex: index }, ctx(saved, 'a'));
    expect(resolved.success).toBe(true);
    const state = resolved.gameState!;
    expect(state.discardPiles.a).toEqual([]);
    expect(state.discardPiles.b).toEqual([]);
    expect(state.handZones.a.cards.map(item => item.id)).toEqual(destination === 'hand' ? [trick.id] : []);
    expect(state.decks.a.drawPile.map(item => item.id)).toEqual(destination === 'deck' ? [trick.id, top.id] : [top.id]);
    expect((await executor.executeResolvePendingEffect({ ...request, optionIndex: index }, ctx(state, 'a'))).success).toBe(false);
  });

  it('waits for Alpine Fortress to shuffle before drawing and rejects an unavailable card', async () => {
    const fortress = card('fortress', 'Alpine Fortress', { cardType: CardType.SCHEME,
      effects: specialRosterEffects('golden-bat', { id: 'fortress', name: 'Alpine Fortress' }, []) });
    const stored = card('stored', 'Saved card', {});
    const top = card('top', 'Top card', {});
    const base = game('golden-bat', 'nikola-tesla', [fortress]);
    const start = { ...base, discardPiles: { ...base.discardPiles, a: [stored] },
      decks: { ...base.decks, a: { cards: [top], drawPile: [top] } } };
    const played = (await executor.executePlayScheme({ gameId: 'roster', cardId: fortress.id }, ctx(start, 'a'))).gameState!;
    expect(played.handZones.a.cards).toHaveLength(0);
    const restored = deserializeGameState(serializeGameState(played));
    const effectId = restored.metadata.pendingEffects![0].id;
    const argument = { gameId: restored.gameId, effectId, cardIds: [stored.id] };
    expect((await executor.executeResolvePendingEffect({ ...argument, cardIds: [top.id] }, ctx(restored, 'a'))).success).toBe(false);
    const drawn = (await executor.executeResolvePendingEffect(argument, ctx(restored, 'a'))).gameState!;
    expect(drawn.handZones.a.cards.map(item => item.id).sort()).toEqual([stored.id, top.id]);
    expect((await executor.executeResolvePendingEffect(argument, ctx(drawn, 'a'))).success).toBe(false);
  });

  it('matches Quite a Pair by printed title after restoring older hand data', async () => {
    const name = 'Quite a Pair';
    const played = card('pair', name, {
      effects: specialRosterEffects('annie-christmas', { id: 'pair', name }, []),
    });
    const first = card('first', 'Lagniappe', { nameEn: '' });
    const second = card('second', 'Lagniappe', { nameEn: '' });
    const different = card('different', 'Second Wind', { nameEn: '' });
    const defense = card('defense', 'Defense', { cardType: CardType.DEFENSE, defenseValue: 1 });
    const start = game('annie-christmas', 'dr-jill-trent', [played, first, second, different], [defense]);
    const paused = await resolve(await defend(await attack(start, played.id), defense.id));
    const pending = paused.metadata.pendingEffects![0];
    expect(pending.revealedCards?.map(item => item.id)).toEqual([first.id, second.id]);

    const restored = deserializeGameState(serializeGameState({
      ...paused, metadata: { ...paused.metadata, pendingEffects: [{
        ...pending, revealedCards: [first, second, different],
      }] },
    }));
    const request = { gameId: restored.gameId, effectId: pending.id };
    for (const cardIds of [[first.id, different.id], [first.id, first.id]]) {
      expect((await executor.executeResolvePendingEffect({ ...request, cardIds }, ctx(restored, 'a'))).success)
        .toBe(false);
    }
    const matching = { ...request, cardIds: [first.id, second.id] };
    expect((await executor.executeResolvePendingEffect(matching, ctx(restored, 'b'))).success).toBe(false);
    const accepted = await executor.executeResolvePendingEffect(matching, ctx(restored, 'a'));
    expect(accepted.success).toBe(true);
    expect(accepted.gameState!.metadata.lastHandShield?.cardName).toBe('Lagniappe ×2');
    expect((await executor.executeResolvePendingEffect(matching, ctx(accepted.gameState!, 'a'))).success).toBe(false);
  });

  it.each([
    { revealingSide: 'a', protectedCard: true },
    { revealingSide: 'b', protectedCard: true },
    { revealingSide: 'a', protectedCard: false },
  ])('respects cancellation protection after Quite a Pair on side $revealingSide (protected: $protectedCard)', async ({
    revealingSide, protectedCard,
  }) => {
    const pairName = 'Quite a Pair';
    const reveal = card('reveal', pairName, {
      cardType: CardType.VERSATILE, defenseValue: 2,
      effects: specialRosterEffects('annie-christmas', { id: 'reveal', name: pairName }, []),
    });
    const opposing = card('opposing', 'Opposing card', {
      cardType: CardType.VERSATILE, defenseValue: 2,
      text: protectedCard ? "This card's effects cannot be canceled." : undefined,
    }, { after: 'Draw 1 card.' });
    const first = card('first', 'Lagniappe', {});
    const second = card('second', 'Lagniappe', {});
    const top = card('top', 'Top card', {});
    const attacking = revealingSide === 'a';
    const opponent = attacking ? 'b' : 'a';
    const base = attacking
      ? game('annie-christmas', 'dr-jill-trent', [reveal, first, second], [opposing])
      : game('dr-jill-trent', 'annie-christmas', [opposing], [reveal, first, second]);
    const start = { ...base, decks: { ...base.decks, [opponent]: { cards: [top], drawPile: [top] } } };
    const paused = await resolve(await defend(await attack(start, attacking ? reveal.id : opposing.id),
      attacking ? opposing.id : reveal.id));
    const saved = deserializeGameState(serializeGameState(paused));
    const accepted = await executor.executeResolvePendingEffect({
      gameId: saved.gameId, effectId: saved.metadata.pendingEffects![0].id, cardIds: [first.id, second.id],
    }, ctx(saved, revealingSide));
    expect(accepted.success).toBe(true);
    const finished = accepted.gameState!;
    expect(finished.metadata.lastHandShield?.cardName).toBe('Lagniappe ×2');
    const combat = finished.metadata.lastCombat!;
    expect(attacking ? combat.defenderCardCancelled : combat.attackerCardCancelled).toBe(!protectedCard);
    expect(finished.handZones[opponent].cards.map(item => item.id)).toEqual(protectedCard ? [top.id] : []);
  });

  it.each([
    { ownBoost: 0, opposingBoost: undefined, damage: 3 },
    { ownBoost: undefined, opposingBoost: undefined, damage: 0 },
    { ownBoost: undefined, opposingBoost: 0, damage: 0 },
    { ownBoost: 0, opposingBoost: 0, damage: 0 },
    { ownBoost: 2, opposingBoost: 1, damage: 3 },
  ])('resolves Battle of Wits with deck boosts $ownBoost and $opposingBoost', async ({
    ownBoost, opposingBoost, damage,
  }) => {
    const name = 'Battle of Wits';
    const strike = card('battle', name, {
      effects: specialRosterEffects('dr-jill-trent', { id: 'battle', name }, []),
    });
    const defense = card('defense', 'Defense', { cardType: CardType.DEFENSE, defenseValue: strike.attackValue });
    const ownTop = ownBoost === undefined ? [] : [card('own-top', 'Own top card', { boostValue: ownBoost })];
    const opposingTop = opposingBoost === undefined ? [] : [card('opposing-top', 'Opponent top card', { boostValue: opposingBoost })];
    const start = { ...game('dr-jill-trent', 'annie-christmas', [strike], [defense]),
      decks: { a: { cards: ownTop, drawPile: ownTop }, b: { cards: opposingTop, drawPile: opposingTop } } };
    const finished = await resolve(await defend(await attack(start, strike.id), defense.id));
    expect(finished.fighters.find(fighter => fighter.id === 'b-hero')?.health).toBe(12 - damage);
    expect(finished.decks.a.drawPile).toEqual(ownTop);
    expect(finished.decks.b.drawPile).toEqual(opposingTop);
  });

  it.each([
    { attackerId: 'a-hero', stasis: false, finalAttack: 5 },
    { attackerId: 'charlie', stasis: false, finalAttack: 3 },
    { attackerId: 'a-hero', stasis: true, finalAttack: 3 },
  ])('limits Necklace of Pearls to Annie’s own, unlocked attacks ($attackerId, stasis: $stasis)', async ({
    attackerId, stasis, finalAttack,
  }) => {
    const strike = card('strike', 'Strike', {});
    const name = 'Stasis Diffuser';
    const defense = card('defense', name, { cardType: CardType.VERSATILE, defenseValue: 1,
      effects: stasis ? specialRosterEffects('dr-jill-trent', { id: 'defense', name }, []) : [] });
    const base = game('annie-christmas', 'dr-jill-trent', [strike], [defense]);
    const [annie, jill] = base.fighters;
    const charlie: Fighter = { ...annie, id: 'charlie', name: 'Charlie', type: FighterType.MINION,
      health: 5, position: { x: 2, y: 0 } };
    const cells = [[...base.boardState.cells[0], { x: 2, y: 0, type: 'normal' as const }]];
    const start = { ...base, fighters: [{ ...annie, health: 6 }, jill, charlie],
      boardState: { ...base.boardState, width: 3, cells },
      players: [{ ...base.players[0], fighterIds: [annie.id, charlie.id] }, base.players[1]] };
    const finished = await resolve(await defend(await attack(start, strike.id, attackerId), defense.id));
    expect(finished.metadata.lastCombat?.finalAttack).toBe(finalAttack);
    expect(finished.fighters.find(fighter => fighter.id === jill.id)?.health).toBe(12 - (finalAttack - 1));
  });

  it('resumes Caught Red-Handed when only one card remains, including older saved choices', async () => {
    const caught = card('caught', 'Caught Red-Handed', {
      effects: specialRosterEffects('dr-jill-trent', { id: 'caught', name: 'Caught Red-Handed' }, []),
    });
    const defense = card('defense', 'Defense', { cardType: CardType.DEFENSE, defenseValue: 1 });
    const left = card('left', 'Last card', {});
    const start = game('dr-jill-trent', 'annie-christmas', [caught], [defense, left]);
    const paused = await resolve(await defend(await attack(start, caught.id), defense.id));
    const pending = paused.metadata.pendingEffects![0];
    expect(pending).toMatchObject({ type: 'DISCARD_CARDS', playerId: 'b', value: 1 });
    const restored = deserializeGameState(serializeGameState({
      ...paused, metadata: { ...paused.metadata, pendingEffects: [{ ...pending, value: 2 }] },
    }));
    expect(stateService.filterPrivateData(restored, 'b').metadata.pendingEffects![0].value).toBe(1);
    expect(await executor.buildSystemPendingFallback(restored.metadata.pendingEffects![0], restored))
      .toEqual({ cardIds: [left.id] });
    const request = { gameId: restored.gameId, effectId: pending.id, cardIds: [left.id] };
    expect((await executor.executeResolvePendingEffect(request, ctx(restored, 'a'))).success).toBe(false);
    const accepted = await executor.executeResolvePendingEffect(request, ctx(restored, 'b'));
    expect(accepted.success).toBe(true);
    expect(accepted.gameState!.handZones.b.cards).toHaveLength(0);
    expect(accepted.gameState!.metadata.pendingEffects ?? []).toHaveLength(0);
  });

  it('lets Annie move both combatants independently with Keep Your Hands to Yourself', async () => {
    const name = 'Keep Your Hands to Yourself';
    const defense = card('defense', name, { cardType: CardType.VERSATILE, defenseValue: 2,
      effects: specialRosterEffects('annie-christmas', { id: 'defense', name }, []) });
    const strike = card('strike', 'Strike', {});
    const third = { ...game('dr-jill-trent', 'annie-christmas', []).fighters[1], id: 'charlie',
      type: FighterType.MINION, position: { x: 2, y: 0 } };
    const base = game('dr-jill-trent', 'annie-christmas', [strike], [defense]);
    const cells = [0, 1].map(y => [0, 1, 2].map(x => ({ x, y, type: 'normal' as const })));
    const start = { ...base, fighters: [...base.fighters, third],
      boardState: { ...base.boardState, width: 3, height: 2, cells } };
    const paused = await resolve(await defend(await attack(start, strike.id), defense.id));
    const first = paused.metadata.pendingEffects![0];
    expect(first).toMatchObject({ type: 'MOVE', playerId: 'b', fighterIds: ['b-hero'], value: 2, optional: true });
    const next = await executor.executeDeclinePendingEffect({
      gameId: paused.gameId, effectId: first.id,
    }, ctx(paused, 'b'));
    expect(next.success).toBe(true);
    expect(next.gameState!.metadata.pendingEffects![0]).toMatchObject({
      type: 'MOVE', playerId: 'b', fighterIds: ['a-hero'], value: 2, optional: true, targetsOpponent: true,
    });
  });
});

describe('Slings and Arrows public resources', () => {
  it('ends the Sisters’ game only when the last sister is defeated', () => {
    const state = game('the-wayward-sisters', 'hamlet', []);
    const third = { ...state.fighters[0], id: 'third', position: { x: -1, y: -1 } };
    const knockedOut = applyTerminalState({ ...state, fighters: [{ ...state.fighters[0], health: 0 }, state.fighters[1], third] });
    expect(knockedOut.players[0].isAlive).toBe(true);
    expect(knockedOut.phase).toBe(GamePhase.ACTION_MANEUVER);
    const finished = applyTerminalState({ ...knockedOut, fighters: knockedOut.fighters.map(fighter =>
      fighter.id === third.id ? { ...fighter, health: 0 } : fighter) });
    expect(finished.metadata.winnerId).toBe('b');
  });

  it('persists the cauldron, rejects a foreign choice and casts each ingredient set once', async () => {
    const a = card('bat', 'Ward', {});
    const b = card('snake', 'Toil And Trouble', {});
    const c = card('lizard', 'The Stars Align', {});
    const ready = [a, b, c].reduce((state, item) => addToCauldron(state, 'a', item), game('the-wayward-sisters', 'hamlet', []));
    const saved = deserializeGameState(serializeGameState(offerSistersSpell(ready, 'a')));
    const choice = saved.metadata.pendingEffects![0];
    const answer = { gameId: 'roster', effectId: choice.id, optionIndex: 3, expectedSequenceNumber: saved.sequenceNumber };
    expect((await executor.executeResolvePendingEffect(answer, ctx(saved, 'b'))).success).toBe(false);
    const cast = (await executor.executeResolvePendingEffect(answer, ctx(saved, 'a'))).gameState!;
    expect(cast.metadata.cauldrons?.a).toEqual([]);
    expect(cast.discardPiles.a.map(item => item.id)).toEqual(['bat', 'snake', 'lizard']);
    expect(cast.metadata.actionsRemaining).toBe(2);
    expect((await executor.executeResolvePendingEffect(answer, ctx(cast, 'a'))).success).toBe(false);
  });

  it.each([
    ['RECOVER', 'RECOVER_CAULDRON'],
    ['REFILL', 'MOVE_DISCARD_TO_CAULDRON'],
  ] as const)('publishes a one-card cauldron choice for %s after reconnecting', async (operation, cardChoice) => {
    const cards = [card('bat', 'Ward', {}), card('snake', 'Toil And Trouble', {}), card('lizard', 'The Stars Align', {})];
    const base = game('the-wayward-sisters', 'titania', []);
    const ready = operation === 'RECOVER'
      ? cards.reduce((state, item) => addToCauldron(state, 'a', item), base)
      : { ...base, discardPiles: { ...base.discardPiles, a: cards } };
    const opened = await effects.executeChosenEffects(ready, [{
      id: 'cauldron-pick', type: EffectType.SISTERS_CAULDRON, timing: EffectTiming.AFTER_COMBAT, cauldronOperation: operation,
    }], 'a');
    const restored = deserializeGameState(serializeGameState(opened.state));
    const pending = restored.metadata.pendingEffects![0];
    expect(pending).toMatchObject({ type: 'REVEALED_CARD_CHOICE', cardChoice, value: 1 });
    const submit = { gameId: 'roster', effectId: pending.id, cardIds: ['bat'] };
    expect((await executor.executeResolvePendingEffect({ ...submit, cardIds: ['bat', 'snake'] },
      ctx(restored, 'a'))).success).toBe(false);
    const accepted = await executor.executeResolvePendingEffect(submit, ctx(restored, 'a'));
    expect(accepted.success).toBe(true);
    expect(accepted.gameState?.metadata.cauldrons?.a?.map(item => item.id)).toEqual(
      operation === 'RECOVER' ? ['snake', 'lizard'] : ['bat']);
  });

  it('schedules a line completion at ten and discards an overlong line without the effect', () => {
    const first = card('horse', 'My Kingdom For a Horse', {});
    const four = card('ides', 'The Ides Of March', {});
    const six = card('once', 'Once More Unto The Breach', {});
    const state = setShakespeareLine(game('shakespeare', 'titania', []), 'a', [first]);
    const exact = addToShakespeareLine({ ...state, discardPiles: { a: [four] } }, { playerId: 'a', card: four });
    const saved = deserializeGameState(serializeGameState(exact));
    expect(shakespeareLine(saved, 'a').map(item => item.id)).toEqual(['horse', 'ides']);
    expect(saved.metadata.lineCompletions?.map(item => item.card.id)).toEqual(['ides']);
    const resolved = flushShakespeareLine(saved, 'a');
    for (const viewer of ['a', 'b']) {
      const snapshot = stateService.filterPrivateData(resolved, viewer);
      const effects = snapshot.fighters.find(fighter => fighter.ownerId === 'a' && fighter.type === FighterType.HERO)!.effects;
      expect(effects.map(effect => effect.type)).toEqual(expect.arrayContaining(['verse-0', 'sonnet-completed-1']));
      expect(snapshot.metadata.shakespeareCompletions).toBeUndefined();
      expect(snapshot.fighters.find(fighter => fighter.ownerId === 'b')!.effects.map(effect => effect.type))
        .not.toContain('sonnet-completed-1');
    }
    const overflow = addToShakespeareLine({ ...state, discardPiles: { a: [six] } }, { playerId: 'a', card: six });
    expect(shakespeareLine(overflow, 'a')).toHaveLength(0);
    expect(overflow.discardPiles.a.map(item => item.id)).toEqual(['horse', 'once']);
    expect(overflow.metadata.lineCompletions).toBeUndefined();
    expect(overflow.metadata.shakespeareCompletions).toBeUndefined();
  });

  it('keeps glamour order private and preserves the discard until a following turn', () => {
    const state = game('titania', 'shakespeare', []);
    const start = startTitaniaTurn({ ...state, metadata: { ...state.metadata,
      glamours: { a: { deck: ['sleep', 'love'], discard: [] } } } });
    expect(damageFighter(start.fighters[0], 2).health).toBe(12);
    expect(damageFighter(start.fighters[0], 2, true).health).toBe(10);
    const discarded = discardGlamour(start, 'a');
    const saved = deserializeGameState(serializeGameState(discarded));
    expect(saved.metadata.glamours?.a).toEqual({ deck: ['love'], discard: ['sleep'] });
    expect(stateService.filterPrivateData(saved, 'b').metadata.glamours).toBeUndefined();
    expect(startTitaniaTurn(saved).metadata.glamours?.a.active).toBe('love');
  });
});

describe("Sun's Origin and Hamlet", () => {
  function withGuard(state: GameState): GameState {
    const guard: Fighter = {
      ...state.fighters[0], id: 'guard', type: FighterType.MINION, name: 'Honor Guard',
      health: 6, maxHealth: 6, position: { x: 2, y: 0 },
    };
    return { ...state, fighters: [...state.fighters, guard],
      players: state.players.map(player => player.userId === 'a' ? { ...player, fighterIds: ['a-hero', guard.id] } : player),
      boardState: { ...state.boardState, width: 3,
        cells: [[...state.boardState.cells[0], { x: 2, y: 0, type: 'normal' }]] as GameState['boardState']['cells'] } };
  }

  it('damages a flanked opponent once when both controlled fighters are adjacent', async () => {
    const scheme = card('flank', 'Demon King', { cardType: CardType.SCHEME }, {
      fullText: 'Deal 2 damage to each opposing flanked fighter.',
    });
    const lone = game('oda-nobunaga', 'tomoe-gozen', [scheme]);
    const single = await effects.executeOnPlayEffects(lone, scheme, 'a');
    expect(single.state.fighters[1].health).toBe(12);
    const flanked = await effects.executeOnPlayEffects(withGuard(lone), scheme, 'a');
    expect(flanked.state.fighters.map(fighter => fighter.health)).toEqual([12, 10, 6]);
  });

  it('caps only combat damage against the protecting fighter', async () => {
    const blow = card('blow', 'Blow', { attackValue: 7 });
    const guard = card('valor', 'Deeds of Valor', { cardType: CardType.DEFENSE, defenseValue: 2 }, {
      during: 'Tomoe Gozen cannot take more than 2 combat damage this combat.',
    });
    const base = game('oda-nobunaga', 'tomoe-gozen', [blow], [guard]);
    const ready = { ...base, fighters: [base.fighters[0], { ...base.fighters[1], name: 'Tomoe Gozen' }] };
    const state = await resolve(await defend(await attack(ready, blow.id), guard.id));
    expect(state.fighters[1].health).toBe(10);
    expect(state.metadata.lastCombat?.defenderDamage).toBe(2);
  });

  it('lets a pending move traverse an enemy sidekick only when the effect allows it', () => {
    const base = withGuard(game('oda-nobunaga', 'tomoe-gozen', []));
    const sidekick = { ...base.fighters[1], type: FighterType.MINION };
    const state = { ...base, fighters: [base.fighters[0], sidekick] };
    expect(computeReach(state, 'a-hero', 2).dist.has('2:0')).toBe(false);
    expect(computeReach(state, 'a-hero', 2, { passThroughEnemySidekicks: true }).dist.has('2:0')).toBe(true);
    expect(computeReach({ ...state, fighters: base.fighters.slice(0, 2) }, 'a-hero', 2, {
      passThroughEnemySidekicks: true,
    }).dist.has('2:0')).toBe(false);
  });

  it('continues the reveal against the new defender after Spring the Trap is restored', async () => {
    const flash = card('flash', 'Flash of Steel', {}, {
      immediately: "If the opposing fighter is a hero, cancel all effects on your opponent's card.",
    });
    const spring = card('spring', 'Spring the Trap', { cardType: CardType.DEFENSE, defenseValue: 2 }, {
      immediately: 'Your fighter may swap spaces with an adjacent friendly fighter. If they do, the other fighter is now the defender.',
      after: 'Deal 1 damage to the opposing fighter.',
    });
    const base = game('tomoe-gozen', 'oda-nobunaga', [flash], [spring]);
    const ready: GameState = { ...base, fighters: [base.fighters[0], { ...base.fighters[1], type: FighterType.MINION },
      { ...base.fighters[1], id: 'oda', position: { x: 2, y: 0 } }],
      boardState: { ...base.boardState, width: 3, cells: [[...base.boardState.cells[0], { x: 2, y: 0, type: 'normal' }]] },
    };
    const paused = await resolve(await defend(await attack(ready, flash.id), spring.id));
    const resumed = deserializeGameState(serializeGameState(paused));
    const choice = resumed.metadata.pendingEffects![0];
    const answer = { gameId: 'roster', effectId: choice.id, fighterId: 'oda', expectedSequenceNumber: resumed.sequenceNumber };
    expect((await executor.executeResolvePendingEffect({ ...answer, fighterId: 'a-hero' }, ctx(resumed, 'b'))).success).toBe(false);
    const result = (await executor.executeResolvePendingEffect(answer, ctx(resumed, 'b'))).gameState!;
    expect(result.metadata.lastCombat?.defenderCardCancelled).toBe(true);
    expect(result.fighters.find(fighter => fighter.id === 'oda')).toMatchObject({ position: { x: 1, y: 0 }, health: 11 });
    expect(result.fighters[0].health).toBe(12);
    expect((await executor.executeResolvePendingEffect(answer, ctx(result, 'b'))).success).toBe(false);
  });

  it('applies Tomoe’s damage at each zone exit along a maneuver, including a return to the same zone', async () => {
    const state = game('oda-nobunaga', 'tomoe-gozen', []);
    const route = [1, 2, 3, 4].map(x => ({ x, y: 0 }));
    const boardState = { ...state.boardState, width: 6,
      cells: [[0, 1, 2, 3, 4, 5].map(x => ({ x, y: 0, type: 'normal' as const, zones: [x % 2 ? 'B' : 'A'] }))] };
    const ready: GameState = { ...state, boardState,
      fighters: [{ ...state.fighters[0], movement: 4 }, { ...state.fighters[1], position: { x: 5, y: 0 } }],
      metadata: { ...state.metadata, pendingManeuver: { id: 'route', playerId: 'a' } },
    };
    const moved = await executor.executeManeuver({ gameId: 'roster', maneuverId: 'route',
      moves: [{ fighterId: 'a-hero', path: route }] }, ctx(ready, 'a'));
    expect(moved.success).toBe(true);
    expect(moved.gameState?.fighters[0]).toMatchObject({ health: 10, position: { x: 4, y: 0 } });
  });

  it('restores Hamlet’s mandatory choice and deals the cost to a single friendly fighter', async () => {
    const started = openHamletTurnChoice(withGuard(game('hamlet', 'titania', [])));
    const saved = deserializeGameState(serializeGameState(started));
    const question = saved.metadata.pendingEffects![0];
    const answer = { gameId: 'roster', effectId: question.id, optionIndex: 1, expectedSequenceNumber: saved.sequenceNumber };
    expect((await executor.executeResolvePendingEffect(answer, ctx(saved, 'b'))).success).toBe(false);
    const answered = (await executor.executeResolvePendingEffect(answer, ctx(saved, 'a'))).gameState!;
    expect(answered.fighters[0].effects).toContainEqual(expect.objectContaining({ type: 'turnAttackBonus', value: 2 }));
    const damage = answered.metadata.pendingEffects![0];
    const target = { gameId: 'roster', effectId: damage.id, fighterId: 'guard', expectedSequenceNumber: answered.sequenceNumber };
    expect((await executor.executeResolvePendingEffect({ ...target, fighterId: 'b-hero' }, ctx(answered, 'a'))).success).toBe(false);
    const applied = (await executor.executeResolvePendingEffect(target, ctx(answered, 'a'))).gameState!;
    expect(applied.fighters.map(fighter => fighter.health)).toEqual([12, 12, 4]);
    expect((await executor.executeResolvePendingEffect(target, ctx(applied, 'a'))).success).toBe(false);
  });
});

describe('Wukong and Genie opening choices', () => {
  it('summons one distinct clone onto a linked free cell and pays once after reconnect', async () => {
    const base = game('sun-wukong', 'medusa', []);
    const reserve = Array.from({ length: 3 }, (_, index): Fighter => ({
      ...base.fighters[0], id: `a-clone-${index}`, type: FighterType.MINION, name: 'Clones',
      health: 0, maxHealth: 1, isDefeated: true, position: { x: -1, y: -1 },
    }));
    const cells = [[
      { ...base.boardState.cells[0][0], links: [{ x: 1, y: 0 }, { x: 2, y: 0 }] },
      base.boardState.cells[0][1],
      { x: 2, y: 0, type: 'normal' },
      { x: 3, y: 0, type: 'normal' },
    ]] as GameState['boardState']['cells'];
    const choice = openWukongTurnChoice({
      ...base, fighters: [...base.fighters, ...reserve], boardState: { ...base.boardState, width: 4, cells },
    });
    const restored = deserializeGameState(serializeGameState(choice));
    const pending = restored.metadata.pendingEffects![0];
    expect(pending.allowedCells).toEqual([{ x: 2, y: 0 }]);
    const dto = {
      gameId: 'roster', effectId: pending.id, fighterId: reserve[0].id, x: 2, y: 0,
      expectedSequenceNumber: restored.sequenceNumber,
    };
    for (const illegal of [{ ...dto, fighterId: reserve[1].id }, { ...dto, x: 1 }, { ...dto, x: 3 }]) {
      expect((await executor.executeResolvePendingEffect(illegal, ctx(restored, 'a'))).success).toBe(false);
    }
    expect((await executor.executeResolvePendingEffect(dto, ctx(restored, 'b'))).success).toBe(false);
    const resolved = await executor.executeResolvePendingEffect(dto, ctx(restored, 'a'));
    expect(resolved.success).toBe(true);
    const next = resolved.gameState!;
    expect(next.fighters[0].health).toBe(11);
    expect(next.fighters[2]).toMatchObject({ id: reserve[0].id, health: 1, isDefeated: false, position: { x: 2, y: 0 } });
    expect(next.fighters.slice(3)).toEqual(reserve.slice(1));
    expect(next.metadata.lastMovement).toBeUndefined();
    expect((await executor.executeResolvePendingEffect(dto, ctx(next, 'a'))).success).toBe(false);
  });

  it('times out a restored Sly Monkey choice onto a legal cell and places one clone', async () => {
    const strike = card('sly', 'Sly Monkey', {}, {
      after: "If Sun Wukong played this card, summon a Clone in Sun Wukong's space, then place Sun Wukong in a space in his zone.",
    });
    const defense = card('defense', 'Defense', { cardType: CardType.DEFENSE, defenseValue: 2 });
    const base = game('sun-wukong', 'bloody-mary', [strike], [defense]);
    const hero = { ...base.fighters[0], name: 'Sun Wukong', position: { x: 2, y: 0 } };
    const clone: Fighter = { ...hero, id: 'reserve-clone', type: FighterType.MINION, name: 'Clones',
      health: 0, maxHealth: 1, isDefeated: true, position: { x: -1, y: -1 } };
    const cells = [[0, 1, 2, 3].map(x => ({ x, y: 0, type: 'normal' as const, zones: [x < 2 ? 'outer' : 'home'] }))];
    const start = { ...base, fighters: [hero, base.fighters[1], clone],
      boardState: { ...base.boardState, width: 4, cells } };
    const paused = await resolve(await defend(await attack(start, strike.id), defense.id));
    const restored = deserializeGameState(serializeGameState(paused));
    const pending = restored.metadata.pendingEffects![0];
    expect(pending).toMatchObject({ type: 'PLACE', allowedCells: [{ x: 3, y: 0 }] });

    const expected = { fighterId: hero.id, x: 3, y: 0 };
    expect(await executor.buildSystemPendingFallback(pending, restored)).toEqual(expected);
    expect(new AiDecisionService(adjacency).decide(restored, 'a')).toEqual({
      kind: 'resolveMove', effectId: pending.id, ...expected,
    });
    const dto = { gameId: restored.gameId, effectId: pending.id, ...expected };
    expect((await executor.executeResolvePendingEffect({ ...dto, x: 0 }, ctx(restored, 'a'))).success).toBe(false);
    expect((await executor.executeResolvePendingEffect(dto, ctx(restored, 'b'))).success).toBe(false);
    const result = await executor.executeResolvePendingEffect(dto, ctx(restored, 'a'));
    expect(result.success).toBe(true);
    const done = result.gameState!;
    expect(done.fighters.find(fighter => fighter.id === hero.id)?.position).toEqual({ x: 3, y: 0 });
    expect(done.fighters.find(fighter => fighter.id === clone.id)).toMatchObject({
      health: 1, position: hero.position, isDefeated: false,
    });
    expect(done.metadata.pendingEffects ?? []).toHaveLength(0);
    expect((await executor.executeResolvePendingEffect(dto, ctx(done, 'a'))).success).toBe(false);
  });

  it('gives Genie exactly one action on a valid sacrifice after restoring the pending choice', async () => {
    const own = card('own', 'Own', {});
    const enemy = card('enemy', 'Enemy', {});
    const opened = openGenieTurnChoice(game('the-genie', 'medusa', [own], [enemy]));
    const restored = deserializeGameState(serializeGameState(opened));
    const dto = { gameId: 'roster', effectId: restored.metadata.pendingEffects![0].id, cardIds: [own.id] };
    expect((await executor.executeResolvePendingEffect({ ...dto, cardIds: [enemy.id] }, ctx(restored, 'a'))).success).toBe(false);
    expect((await executor.executeResolvePendingEffect(dto, ctx(restored, 'b'))).success).toBe(false);
    const resolved = await executor.executeResolvePendingEffect(dto, ctx(restored, 'a'));
    expect(resolved.success).toBe(true);
    expect(resolved.gameState!.metadata.actionsRemaining).toBe(2);
    expect(resolved.gameState!.discardPiles.a.map(card => card.id)).toEqual([own.id]);
    expect((await executor.executeResolvePendingEffect(dto, ctx(resolved.gameState!, 'a'))).success).toBe(false);
  });

  it('holds the turn for a boosted Houdini placement and accepts a free space outside movement range', async () => {
    const boost = card('boost', 'Boost', { boostValue: 1 });
    const draw = card('draw', 'Draw', {});
    const base = game('harry-houdini', 'the-genie', [boost]);
    const widened = {
      ...base,
      boardState: { ...base.boardState, width: 6, cells: [
        Array.from({ length: 6 }, (_, x) => ({ x, y: 0, type: 'normal' })),
      ] as GameState['boardState']['cells'] },
      decks: { ...base.decks, a: { ...base.decks.a, cards: [draw], drawPile: [draw] } },
    };
    const began = await executor.executeBeginManeuver({ gameId: 'roster', expectedSequenceNumber: widened.sequenceNumber }, ctx(widened, 'a'));
    expect(began.success).toBe(true);
    const opened = began.gameState!;
    const moved = await executor.executeManeuver({
      gameId: 'roster', maneuverId: opened.metadata.pendingManeuver!.id, boostCardId: boost.id,
    }, ctx(opened, 'a'));
    expect(moved.success).toBe(true);
    const resumed = deserializeGameState(serializeGameState(moved.gameState!));
    expect(resumed.currentTurnPlayerId).toBe('a');
    expect(resumed.metadata.pendingEffects?.[0].fighterIds).toEqual(['a-hero']);
    const dto = { gameId: 'roster', effectId: resumed.metadata.pendingEffects![0].id, fighterId: 'a-hero', x: 5, y: 0 };
    expect((await executor.executeResolvePendingEffect({ ...dto, x: 1 }, ctx(resumed, 'a'))).success).toBe(false);
    const placed = await executor.executeResolvePendingEffect(dto, ctx(resumed, 'a'));
    expect(placed.success).toBe(true);
    expect(placed.gameState!.fighters[0].position).toEqual({ x: 5, y: 0 });
    expect(placed.gameState!.currentTurnPlayerId).toBe('b');
    expect((await executor.executeResolvePendingEffect(dto, ctx(placed.gameState!, 'a'))).success).toBe(false);
  });

  it('reflects Golden Chain Mail damage onto the attacker and preserves the defender', async () => {
    const guard = card('guard', 'Golden Chain Mail', { cardType: CardType.DEFENSE, defenseValue: 2 }, {
      during: 'Any combat damage you would take is dealt to the opposing fighter instead.',
    });
    const blow = card('blow', 'Blow', { attackValue: 5 });
    let state = await attack(game('medusa', 'sun-wukong', [blow], [guard]), blow.id);
    state = await defend(state, guard.id);
    state = await resolve(state);
    expect(state.fighters.map(fighter => fighter.health)).toEqual([9, 12]);
    expect(state.metadata.lastCombat?.defenderDamage).toBe(0);
  });

  it('returns a lethally hit Houdini at 4 HP even when the attacker tries to cancel the defense effects', async () => {
    const guard = card('guard', 'All Part of the Show', {
      cardType: CardType.DEFENSE, defenseValue: 1, text: "This card's effect cannot be canceled.",
    }, { after: 'If your fighter was defeated, set their health to 4 instead and place them in any space.' });
    const blow = card('blow', 'Blow', { attackValue: 5 }, { immediately: "Cancel all effects on your opponent's card." });
    const base = game('medusa', 'harry-houdini', [blow], [guard]);
    const cells = [[...base.boardState.cells[0], { x: 2, y: 0, type: 'normal' }]] as GameState['boardState']['cells'];
    let state = await attack({ ...base, fighters: [base.fighters[0], { ...base.fighters[1], health: 2 }],
      boardState: { ...base.boardState, width: 3, cells } }, blow.id);
    state = await defend(state, guard.id);
    state = await resolve(state);
    expect(state.fighters[1].health).toBe(4);
    state = deserializeGameState(serializeGameState(state));
    const pending = state.metadata.pendingEffects![0];
    expect(pending.allowedCells).toEqual([{ x: 2, y: 0 }]);
    const done = await executor.executeResolvePendingEffect(
      { gameId: 'roster', effectId: pending.id, fighterId: 'b-hero', x: 2, y: 0 }, ctx(state, 'b'));
    expect(done.success).toBe(true);
    expect(done.gameState!.fighters[1]).toMatchObject({ health: 4, position: { x: 2, y: 0 } });
    expect(done.gameState!.metadata.combatResolutionProgress).toBeUndefined();
  });

  it('keeps the opponent hand private while the Magician card is offered and cancels the inspection once', async () => {
    const shield = card('shield', 'A Magician Never Reveals His Secrets', { cardType: CardType.SCHEME }, {
      fullText: "Draw 2 cards. Gain 1 action. If an effect would let an opponent look at your hand, you may reveal this card and cancel that effect.",
    });
    const privateCard = card('hidden-card', 'Private card', {});
    const inspect = card('inspect', 'Fiery Eyes That See', { cardType: CardType.SCHEME }, {
      fullText: "Look at an opponent's hand and choose a card. Put that card on the bottom of their deck. You each draw 1 card.",
    });
    const base = game('sun-wukong', 'harry-houdini', [inspect], [shield, privateCard]);
    const played = await executor.executePlayScheme({ gameId: 'roster', cardId: inspect.id }, ctx(base, 'a'));
    expect(played.success).toBe(true);
    const resumed = deserializeGameState(serializeGameState(played.gameState!));
    const pending = resumed.metadata.pendingEffects![0];
    expect(pending.cardChoice).toBe('REVEAL_HAND_SHIELD');
    expect(JSON.stringify(stateService.filterPrivateData(resumed, 'a'))).not.toContain(privateCard.id);
    const revealed = await executor.executeResolvePendingEffect({
      gameId: 'roster', effectId: pending.id, cardIds: [shield.id],
    }, ctx(resumed, 'b'));
    expect(revealed.success).toBe(true);
    expect(revealed.gameState!.metadata.pendingEffects).toEqual([]);
    expect(revealed.gameState!.metadata.lastHandShield?.cardName).toBe(shield.name);
    expect(revealed.gameState!.handZones.b.cards.map(item => item.id)).toEqual([shield.id, privateCard.id]);
  });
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

async function attack(state: GameState, cardId: string, attackerId = 'a-hero'): Promise<GameState> {
  const result = await executor.executeAttack(
    {
      gameId: 'roster',
      attackerId,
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

describe('Houdini opponent-caused discards', () => {
  it('draws for Bess when an opponent discards her card to boost their attack', async () => {
    const strike = card('ox', 'Ox Form', {}, {
      during: "Your opponent discards 1 random card. Add its BOOST value to this card's attack value.",
    });
    const bess = card('bess', 'And the Beautiful Bess!', { boostValue: 1 });
    const replacement = card('replacement', 'Replacement', {});
    const state = game('sun-wukong', 'harry-houdini', [strike], [bess]);
    const withDeck = { ...state, decks: { ...state.decks, b: {
      cards: [replacement], drawPile: [replacement],
    } } };
    const open = await attack(withDeck, strike.id);
    const finished = await resolve(open);
    expect(finished.discardPiles.b.map(entry => entry.id)).toEqual([bess.id]);
    expect(finished.handZones.b.cards.map(entry => entry.id)).toEqual([replacement.id]);
  });
});

describe('Jekyll and Yennenga roster choices', () => {
  it('persists one fighter across forms, rejects stale or foreign answers and charges Hyde for a maneuver', async () => {
    const aCard = card('named', 'Named card', { bannerName: HYDE });
    const base = game('jekyll-hyde', 'medusa', [aCard]);
    const start = openJekyllTurnChoice({ ...base, fighters: [{ ...base.fighters[0], name: JEKYLL }, base.fighters[1]] });
    const pending = start.metadata.pendingEffects![0];
    const dto = { gameId: 'roster', effectId: pending.id, optionIndex: 1, expectedSequenceNumber: start.sequenceNumber };
    expect((await executor.executeResolvePendingEffect(dto, ctx(start, 'b'))).success).toBe(false);
    const chosen = await executor.executeResolvePendingEffect(dto, ctx(start, 'a'));
    expect(chosen.success).toBe(true);
    const saved = deserializeGameState(serializeGameState(chosen.gameState!));
    expect(saved.fighters[0]).toEqual({ ...start.fighters[0], name: HYDE });
    expect((await executor.executeResolvePendingEffect(dto, ctx(saved, 'a'))).success).toBe(false);
    const result = await executor.executeBeginManeuver({ gameId: 'roster', expectedSequenceNumber: saved.sequenceNumber }, ctx({
      ...saved, decks: { ...saved.decks, a: { cards: [aCard], drawPile: [aCard] } },
    }, 'a'));
    expect(result.success).toBe(true);
    const moved = await executor.executeManeuver({ gameId: 'roster', maneuverId: result.gameState!.metadata.pendingManeuver!.id }, ctx(result.gameState!, 'a'));
    expect(moved.success).toBe(true);
    expect(moved.gameState!.fighters[0].health).toBe(11);
    expect(moved.gameState!.fighters[0].name).toBe(HYDE);
  });

  it('resumes split damage once, respects each archer’s remaining health and kills only the selected archer', async () => {
    const base = game('jekyll-hyde', 'yennenga', [card('blow', 'Blow', { attackValue: 4 })]);
    const archer = (id: string, x: number, health: number): Fighter => ({
      ...base.fighters[1], id, type: FighterType.MINION, name: 'Archers', health, maxHealth: 2,
      position: { x, y: 0 },
    });
    const start: GameState = {
      ...base,
      fighters: [base.fighters[0], { ...base.fighters[1], sidekickIds: ['b-archer-1', 'b-archer-2'] },
        archer('b-archer-1', 2, 1), archer('b-archer-2', 3, 2)],
      boardState: { ...base.boardState, width: 4, cells: [[0, 1, 2, 3].map(x => ({ x, y: 0, type: 'normal', zones: ['blue'] }))] },
    };
    const waiting = await resolve(await attack(start, 'blow'));
    const first = waiting.metadata.pendingEffects![0];
    const input = { gameId: 'roster', effectId: first.id, optionIndex: 1 };
    expect(first.options).toHaveLength(2);
    expect((await executor.executeResolvePendingEffect({ ...input, optionIndex: 2 }, ctx(waiting, 'b'))).success).toBe(false);
    expect((await executor.executeResolvePendingEffect(input, ctx(waiting, 'a'))).success).toBe(false);
    const part = await executor.executeResolvePendingEffect(input, ctx(waiting, 'b'));
    expect(part.success).toBe(true);
    const resumed = deserializeGameState(serializeGameState(part.gameState!));
    expect(resumed.fighters.map(f => f.health)).toEqual([12, 12, 1, 2]);
    expect((await executor.executeResolvePendingEffect(input, ctx(resumed, 'b'))).success).toBe(false);
    const second = resumed.metadata.pendingEffects![0];
    const committed = await executor.executeResolvePendingEffect({ ...input, effectId: second.id }, ctx(resumed, 'b'));
    expect(committed.success).toBe(true);
    expect(committed.gameState!.fighters.map(f => [f.health, !!f.isDefeated])).toEqual([[12, false], [10, false], [0, true], [1, false]]);
    expect(committed.gameState!.metadata.lastCombat?.targetFighterId).toBe('b-hero');
  });
});

describe('Dracula and Invisible Man', () => {
  const board = (state: GameState): GameState => ({ ...state, boardState: {
    ...state.boardState, width: 6, height: 1,
    cells: [Array.from({ length: 6 }, (_, x) => ({ x, y: 0, type: 'normal' as const, zones: ['fog-zone'] }))],
  } });

  async function choose(state: GameState, player: string, fields: { x?: number; y?: number; cardIds?: string[]; fighterId?: string }) {
    const result = await executor.executeResolvePendingEffect({ gameId: state.gameId,
      effectId: state.metadata.pendingEffects![0].id, ...fields }, ctx(state, player));
    expect(result.success).toBe(true);
    return result.gameState!;
  }

  it('sets three distinct fog tokens through the owning player and leaves normal adjacency intact', async () => {
    const start = board(game('invisible-man', 'dracula', []));
    const first = fogPending(start, 'setup', 'a', { mode: 'setup', fighterId: 'a-hero', left: 3 })!;
    expect(first.allowedCells).toEqual([2, 3, 4, 5].map(x => ({ x, y: 0 })));
    let state = { ...start, metadata: { ...start.metadata, pendingEffects: [first] } } as GameState;
    expect((await executor.executeResolvePendingEffect({ gameId: state.gameId, effectId: 'setup', x: 2, y: 0 }, ctx(state, 'b'))).success).toBe(false);
    for (const x of [2, 3, 5]) {
      state = await choose(state, 'a', { x, y: 0 });
      state = deserializeGameState(serializeGameState(state));
    }
    expect(state.metadata.pendingEffects).toEqual([]);
    expect(state.boardState.fog).toEqual({ '2:0': true, '3:0': true, '5:0': true });
    const moved = { ...state, fighters: state.fighters.map(fighter => fighter.id === 'a-hero'
      ? { ...fighter, position: { x: 2, y: 0 } } : fighter) };
    const dest = { x: 5, y: 0 };
    expect(canonicalPath(computeReach(moved, 'a-hero', 1), moved, dest)).toEqual([dest]);
    expect(await adjacency.isAdjacent(moved, { x: 2, y: 0 }, dest)).toBe(false);
    expect(rules.validateManeuver(moved, 'a-hero', undefined, [dest], 'a').valid).toBe(true);
    expect(fogChoiceCells(moved, { mode: 'destination', fighterId: 'a-hero', source: { x: 2, y: 0 }, distance: 1 }))
      .toEqual([{ x: 1, y: 0 }, { x: 2, y: 0 }]);
  });

  it('adds the fog defense bonus after Feint and only when a defense is played', async () => {
    const feint = card('atk', 'Feint', { attackValue: 4 }, { immediately: "Cancel all effects on your opponent's card." });
    const defense = card('def', 'Defense', { cardType: CardType.DEFENSE, defenseValue: 2 });
    const start = game('dracula', 'invisible-man', [feint], [defense]);
    const home = { ...start, boardState: { ...start.boardState, fog: { '1:0': true } } };
    const withDefense = await resolve(await defend(await attack(home, 'atk'), 'def'));
    expect(withDefense.metadata.lastCombat).toMatchObject({ finalAttack: 4, finalDefense: 3, defenderDamage: 1 });
    const withoutDefense = await resolve(await attack(home, 'atk'));
    expect(withoutDefense.metadata.lastCombat).toMatchObject({ finalDefense: 0 });
  });

  it('returns the old attack and runs the replacement reveal with instance privacy', async () => {
    const original = card('old', 'Attack', { attackValue: 5 });
    const alternate = card('new', 'Feint', { cardType: CardType.VERSATILE, attackValue: 2 }, {
      immediately: "Cancel all effects on your opponent's card.",
    });
    const scheme = card('scheme', 'Scheme', { cardType: CardType.SCHEME });
    const bid = card('bid', 'Do My Bidding', { cardType: CardType.DEFENSE, defenseValue: 1 }, {
      immediately: "Return your opponent's attack card to their hand. Look at their hand and choose an attack or versatile card for them to play. (It may be the same card.)",
    });
    const base = game('invisible-man', 'dracula', [original, alternate, scheme], [bid]);
    const pending = await resolve(await defend(await attack(base, 'old'), 'bid'));
    expect(pending.handZones.a.cards.map(c => c.id)).toEqual(['new', 'scheme', 'old']);
    expect(pending.discardPiles.a).toEqual([]);
    expect(stateService.filterPrivateData(pending, 'a').metadata.pendingEffects![0].selectableCardIds).toBeUndefined();
    expect(pending.metadata.pendingEffects![0].selectableCardIds).toEqual(['new', 'old']);
    const finished = await choose(deserializeGameState(serializeGameState(pending)), 'b', { cardIds: ['new'] });
    expect(finished.metadata.lastCombat).toMatchObject({ attackerCardId: 'new', finalAttack: 2, defenderDamage: 1 });
    expect(finished.discardPiles.a.map(c => c.id)).toEqual(['new']);
    expect(finished.handZones.a.cards.some(c => c.id === 'old')).toBe(true);
  });

  it('uses the chosen Beastform count and returns Coded Notes in the chosen order', async () => {
    const pay = card('pay', 'Payment', {});
    const extra = card('extra', 'Extra', {});
    const beast = card('beast', 'Beastform', { attackValue: 3 }, {
      during: "You may discard any number of cards from your hand. This card's value is +1 for each card you discard.",
    });
    const beastChoice = await resolve(await attack(game('dracula', 'invisible-man', [beast, pay, extra]), 'beast'));
    expect(beastChoice.metadata.pendingEffects![0]).toMatchObject({ discardForValue: true, value: 2 });
    const beastResult = await choose(beastChoice, 'a', { cardIds: ['pay'] });
    expect(beastResult.metadata.lastCombat).toMatchObject({ finalAttack: 4 });
    expect(beastResult.handZones.a.cards.map(c => c.id)).toEqual(['extra']);

    const notes = card('notes', 'Coded Notes', { cardType: CardType.SCHEME }, {
      fullText: 'Draw 3 cards, then choose 2 cards from your hand and put them on top of your deck in any order.',
    });
    const draw = ['d1','d2','d3','d4'].map(id => card(id, id, {}));
    const base = game('invisible-man', 'dracula', [notes, pay, extra]);
    const action = await executor.executePlayScheme({ gameId: base.gameId, cardId: 'notes' },
      ctx({ ...base, decks: { ...base.decks, a: { cards: draw, drawPile: draw } } }, 'a'));
    expect(action.success).toBe(true);
    const stacked = await choose(action.gameState!, 'a', { cardIds: ['d2', 'extra'] });
    expect(stacked.decks.a.drawPile.map(c => c.id)).toEqual(['d2', 'extra', 'd4']);
    expect(stacked.handZones.a.cards.map(c => c.id)).toEqual(['pay', 'd1', 'd3']);
  });

  it('hands the second Covert Preparation move to the opponent, excluding the first token', async () => {
    const preparation = card('prep', 'Covert Preparation', { cardType: CardType.VERSATILE }, {
      after: 'Draw 1 card. Move 1 fog token up to 2 spaces, then your opponent moves a different fog token up to 2 spaces.',
    });
    const base = board(game('invisible-man', 'dracula', [preparation]));
    const start = { ...base, boardState: { ...base.boardState, fog: { '1:0': true, '3:0': true, '5:0': true } } };
    let current = await resolve(await attack(start, 'prep'));
    expect(current.metadata.pendingEffects![0]).toMatchObject({ playerId: 'a', fogChoice: { mode: 'source' } });
    current = await choose(current, 'a', { x: 3, y: 0 });
    current = await choose(current, 'a', { x: 2, y: 0 });
    expect(current.metadata.pendingEffects![0]).toMatchObject({ playerId: 'b', fogChoice: { mode: 'source' },
      allowedCells: [{ x: 1, y: 0 }, { x: 5, y: 0 }] });
    current = await choose(current, 'b', { x: 5, y: 0 });
    current = await choose(current, 'b', { x: 4, y: 0 });
    expect(current.boardState.fog).toEqual({ '1:0': true, '2:0': true, '4:0': true });
    expect(current.metadata.pendingEffects).toEqual([]);
  });

  it.each([[false, 1], [true, 3]])('deals the Step Lightly damage on fog=%s before the opponent moves fog', async (onFog, damage) => {
    const step = card('step', 'Step Lightly', { cardType: CardType.SCHEME }, {
      fullText: 'Deal 1 damage to one adjacent fighter. If Invisible Man is on a space with a fog token, deal 3 damage instead. Your opponent then moves a fog token up to 2 spaces.',
    });
    const base = board(game('invisible-man', 'dracula', [step]));
    const fog = onFog ? { '0:0': true, '4:0': true } : { '4:0': true };
    const start = { ...base, boardState: { ...base.boardState, fog } };
    const played = await executor.executePlayScheme({ gameId: start.gameId, cardId: step.id }, ctx(start, 'a'));
    expect(played.success).toBe(true);
    expect(played.gameState!.metadata.pendingEffects![0]).toMatchObject({
      type: 'TARGET_FIGHTER', playerId: 'a', targetFighterIds: ['b-hero'], damage,
    });
    const resolved = await choose(played.gameState!, 'a', { fighterId: 'b-hero' });
    expect(resolved.fighters.find(fighter => fighter.id === 'b-hero')?.health).toBe(12 - damage);
    expect(resolved.metadata.pendingEffects![0]).toMatchObject({ playerId: 'b', fogChoice: { mode: 'source' } });
  });

  it('Vanish keeps the invisible hero alive off the board and restores him before his next action', async () => {
    const vanish = card('vanish', 'Vanish', { cardType: CardType.SCHEME }, {
      fullText: 'Recover 1 health. Remove Invisible Man from the board. At the start of your next turn, place Invisible Man in any space. (If you played this as your first action, end your turn.)',
    });
    const base = board(game('invisible-man', 'dracula', [vanish]));
    const start = { ...base, boardState: { ...base.boardState, fog: { '4:0': true } },
      metadata: { ...base.metadata, actionsRemaining: 2 },
      fighters: base.fighters.map(fighter => fighter.id === 'a-hero' ? { ...fighter, health: 11 } : fighter) };
    const played = await executor.executePlayScheme({ gameId: start.gameId, cardId: 'vanish' }, ctx(start, 'a'));
    expect(played.success).toBe(true);
    const hidden = deserializeGameState(serializeGameState(played.gameState!));
    expect(hidden.currentTurnPlayerId).toBe('b');
    expect(hidden.fighters[0]).toMatchObject({ health: 12, position: { x: -1, y: -1 } });
    expect(hidden.players[0].isAlive).toBe(true);
    const ending = await executor.executeEndTurn({ gameId: hidden.gameId }, ctx({
      ...hidden, metadata: { ...hidden.metadata, actionsRemaining: 0 },
    }, 'b'));
    expect(ending.success).toBe(true);
    expect(ending.gameState!.metadata.pendingEffects![0]).toMatchObject({ playerId: 'a', fogChoice: { mode: 'return' } });
    const returned = await choose(ending.gameState!, 'a', { x: 4, y: 0 });
    expect(returned.fighters[0].position).toEqual({ x: 4, y: 0 });
    expect(returned.metadata).toMatchObject({ actionsRemaining: 2, startedOnFog: true });
  });

  it('skips schemes that would swap with or damage an absent opposing hero', async () => {
    const swap = card('swap', 'Swap', { cardType: CardType.SCHEME }, {
      fullText: 'Choose an opponent. Dracula swaps spaces with their hero. Deal 1 damage to that hero.',
    });
    const base = board(game('dracula', 'invisible-man', [swap]));
    const state = { ...base, fighters: base.fighters.map(fighter => fighter.id === 'b-hero'
      ? { ...fighter, position: { x: -1, y: -1 } } : fighter) };
    const played = await executor.executePlayScheme({ gameId: state.gameId, cardId: swap.id }, ctx(state, 'a'));
    expect(played.success).toBe(true);
    expect(played.gameState!.fighters).toEqual(state.fighters);
  });

  it('spends one action on Vanish after gaining an action earlier in the turn', async () => {
    const bonus = card('extra', 'Extra action', { cardType: CardType.SCHEME }, { fullText: 'Gain 1 action.' });
    const vanish = card('vanish', 'Vanish', { cardType: CardType.SCHEME }, {
      fullText: 'Recover 1 health. Remove Invisible Man from the board. At the start of your next turn, place Invisible Man in any space. (If you played this as your first action, end your turn.)',
    });
    const base = board(game('invisible-man', 'dracula', [bonus, vanish]));
    const start = { ...base, metadata: { ...base.metadata, actionsRemaining: 2 } };
    const gained = await executor.executePlayScheme({ gameId: base.gameId, cardId: bonus.id }, ctx(start, 'a'));
    expect(gained.gameState?.metadata).toMatchObject({ actionsRemaining: 2, actionsTakenThisTurn: 1 });
    const hidden = await executor.executePlayScheme({ gameId: base.gameId, cardId: vanish.id }, ctx(gained.gameState!, 'a'));
    expect(hidden.gameState).toMatchObject({ currentTurnPlayerId: 'a', metadata: { actionsRemaining: 1, actionsTakenThisTurn: 2 } });
    expect(hidden.gameState!.fighters[0].position).toEqual({ x: -1, y: -1 });
  });
});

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
