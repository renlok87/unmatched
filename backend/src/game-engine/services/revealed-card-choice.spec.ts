import { deserializeGameState, GameStateService, serializeGameState } from '../../games/game-state.service';
import { s03Card, s03Engine, s03Fixture } from '../../test/fixtures/s03-engine.fixture';
import { CardType, EffectTiming, EffectType, GameState, HandCard } from '../models';
import { parseCardEffectTexts, upgradeStaleParserEffects } from '../effects/effect-text-parser';

const { executor } = s03Engine();
const waterText = 'Choose a JEET KUNE DO card in your discard pile and add it to your hand.';
const fixture = (fullText: string): GameState => {
  const state = s03Fixture();
  const card: HandCard = {
    ...s03Card('scheme::0'), cardType: CardType.SCHEME, isVisible: true,
    effects: upgradeStaleParserEffects([{
      id: 'legacy', timing: EffectTiming.AFTER_COMBAT, type: EffectType.UNSUPPORTED,
      source: 'parser', parserVersion: 10,
    }], { fullText }, 'scheme'),
  };
  return {
    ...state,
    handZones: { ...state.handZones, a: { ...state.handZones.a, cards: [card] } },
  };
};
const ctx = (state: GameState, userId = 'a') => ({
  userId, gameId: state.gameId, currentState: state,
});
const play = (state: GameState) => executor.executePlayScheme(
  { gameId: state.gameId, cardId: 'scheme::0' }, ctx(state),
);
const head = (state: GameState) => state.metadata.pendingEffects![0];
const resolve = (state: GameState, cardIds?: string[], userId = 'a') =>
  executor.executeResolvePendingEffect(
    { gameId: state.gameId, effectId: head(state).id, cardIds }, ctx(state, userId),
  );
const matching = (id: string) => ({
  ...s03Card(id), cardId: 'eligible', nameEn: 'Jeet Kune Do: Test',
});

describe('revealed card choices', () => {
  it('returns the selected eligible instance and preserves other copies and the extra action', async () => {
    const state = {
      ...fixture(`${waterText} Gain 1 action.`),
      discardPiles: { a: [matching('eligible::0'), s03Card('other::0'), matching('eligible::1')], b: [] },
    };
    const played = await play(state);
    expect(played.success).toBe(true);
    const open = played.gameState!;
    expect(head(open)).toMatchObject({ type: 'REVEALED_CARD_CHOICE', value: 1, playerId: 'a' });
    expect(head(open).revealedCards?.map(card => card.id)).toEqual(['eligible::0', 'eligible::1']);
    expect((await resolve(open, ['eligible::1'], 'b')).success).toBe(false);
    expect((await resolve(open, ['other::0'])).success).toBe(false);
    expect((await resolve(open, ['eligible'])).success).toBe(false);
    expect((await resolve(open, ['eligible::0', 'eligible::0'])).success).toBe(false);

    const answer = await resolve(open, ['eligible::1']);
    expect(answer.success).toBe(true);
    const after = answer.gameState!;
    expect(after.handZones.a.cards.map(card => card.id)).toEqual(['eligible::1']);
    expect(after.discardPiles.a.map(card => card.id)).toEqual(['eligible::0', 'other::0', 'scheme::0']);
    expect(after.metadata.actionsRemaining).toBe(2);
    expect(after.metadata.pendingEffects).toEqual([]);
    const replay = await executor.executeResolvePendingEffect(
      { gameId: after.gameId, effectId: head(open).id, cardIds: ['eligible::1'] }, ctx(after),
    );
    expect(replay.success).toBe(false);
  });

  it('drains the scheme without presenting an empty pick', async () => {
    const applied = await play(fixture(waterText));
    expect(applied.success).toBe(true);
    expect(applied.gameState!.metadata.pendingEffects ?? []).toEqual([]);
    expect(applied.gameState!.metadata.actionsRemaining).toBe(1);
  });

  it('shuffles only an earlier non-scheme discard after Ali Shuffle wins combat', async () => {
    const base = s03Fixture();
    const attack: HandCard = {
      ...s03Card('shuffle::0'), cardType: CardType.ATTACK, attackValue: 2, isVisible: true,
      effects: parseCardEffectTexts({
        after: 'If you won the combat, shuffle a non-scheme card from your discard pile into your deck.',
      }, 'shuffle').effects,
    };
    const prior = { ...attack, id: 'shuffle::1' };
    const scheme = { ...s03Card('scheme::0'), cardType: CardType.SCHEME };
    const defense: HandCard = {
      ...s03Card('defense::0'), cardType: CardType.DEFENSE, defenseValue: 1, isVisible: true,
    };
    const state: GameState = {
      ...base,
      fighters: base.fighters.map(fighter => fighter.id === 'b' ? { ...fighter, position: { x: 1, y: 0 } } : fighter),
      handZones: { a: { cards: [attack], maxSize: 7 }, b: { cards: [defense], maxSize: 7 } },
      discardPiles: { a: [prior, scheme], b: [] },
    };
    const attacked = await executor.executeAttack(
      { gameId: state.gameId, attackerId: 'a', targetId: 'b', cardId: attack.id }, ctx(state),
    );
    expect(attacked.success).toBe(true);
    const defended = await executor.executePlayDefense(
      { gameId: state.gameId, cardId: defense.id }, ctx(attacked.gameState!, 'b'),
    );
    expect(defended.success).toBe(true);
    const resolved = await executor.executeResolveCombat(
      { gameId: state.gameId }, ctx(defended.gameState!),
    );
    expect(resolved.success).toBe(true);
    const pending = resolved.gameState!;
    expect(head(pending).revealedCards?.map(card => card.id)).toEqual([prior.id]);
    expect((await resolve(pending, [attack.id])).success).toBe(false);
    const applied = await resolve(pending, [prior.id]);
    expect(applied.success).toBe(true);
    expect(applied.gameState!.decks.a.drawPile).toContainEqual(expect.objectContaining({ id: prior.id, isVisible: false }));
    expect(applied.gameState!.discardPiles.a.map(card => card.id)).toEqual([scheme.id, attack.id]);
  });

  it.each([
    ["Look at your opponent's hand.", undefined],
    ['Choose an opponent. Look at their hand and choose 1 card for them to discard.', ['secret::1']],
  ])('projects the card faces only to the viewer and resolves %s', async (text, selected) => {
    const source = fixture(text);
    const cards = ['secret::0', 'secret::1'].map(id => ({ ...s03Card(id), isVisible: true }));
    const played = await play({
      ...source,
      handZones: { ...source.handZones, b: { ...source.handZones.b, cards } },
    });
    expect(played.success).toBe(true);
    const open = played.gameState!;
    const view = (viewer: string) => head(GameStateService.prototype.filterPrivateData(open, viewer));
    expect(view('a').revealedCards).toEqual(cards);
    expect(view('b')).toMatchObject({ revealedCount: 2 });
    expect(view('b').revealedCards).toBeUndefined();
    const applied = await resolve(open, selected);
    expect(applied.success).toBe(true);
    expect(applied.gameState!.metadata.pendingEffects).toEqual([]);
    expect(applied.gameState!.handZones.b.cards.map(card => card.id)).toEqual(
      selected ? ['secret::0'] : ['secret::0', 'secret::1'],
    );
    expect(applied.gameState!.discardPiles.b.map(card => card.id)).toEqual(selected ?? []);
  });

  it('passes a matching value to the opponent and uses the boost of their exact discarded card', async () => {
    const source = fixture('Choose an opponent and name a value. Your opponent must choose and discard one card matching that attack or defense value. Their hero takes damage equal to the BOOST value of the discarded card. If they do not have a card of the named value, they must reveal their hand instead.');
    const match = { ...s03Card('secret::0'), defenseValue: 3, boostValue: 2, isVisible: true };
    const other = { ...s03Card('secret::1'), defenseValue: 5, isVisible: true };
    const played = await play({
      ...source, handZones: { ...source.handZones, b: { ...source.handZones.b, cards: [match, other] } },
    });
    expect(played.success).toBe(true);
    const open = played.gameState!;
    expect(head(open)).toMatchObject({ mode: 'NUMBER', playerId: 'a' });
    const answer = await executor.executeResolvePendingEffect(
      { gameId: open.gameId, effectId: head(open).id, optionIndex: 3 }, ctx(open),
    );
    expect(answer.success).toBe(true);
    const discard = answer.gameState!;
    expect(head(discard)).toMatchObject({ playerId: 'b', revealedCards: [match] });
    const privateView = head(GameStateService.prototype.filterPrivateData(discard, 'a'));
    expect(privateView.revealedCards).toBeUndefined();
    expect(privateView.revealedCount).toBeUndefined();
    expect((await resolve(discard, [other.id], 'b')).success).toBe(false);
    const resolved = await resolve(discard, [match.id], 'b');
    expect(resolved.success).toBe(true);
    expect(resolved.gameState!.fighters.find(fighter => fighter.id === 'b')!.health).toBe(8);
    expect(resolved.gameState!.discardPiles.b.map(card => card.id)).toEqual([match.id]);
    expect(resolved.gameState!.handZones.b.cards).toEqual([other]);
  });

  it.each([[4, 10, true], [3, 7, false]])('commits a face-up defense and resolves a prediction of %i', async (prediction, health, cancelled) => {
    const base = s03Fixture();
    const attack: HandCard = {
      ...s03Card('attack::0'), cardType: CardType.ATTACK, attackValue: 4, isVisible: true,
    };
    const defense: HandCard = {
      ...s03Card('defense::0'), cardType: CardType.DEFENSE, defenseValue: 1, isVisible: true,
      effects: parseCardEffectTexts({
        during: "If you predicted the correct value, cancel all effects on your opponent's card and ignore its attack value.",
      }, 'defense').effects,
    };
    const state: GameState = {
      ...base,
      fighters: base.fighters.map(fighter => fighter.id === 'b' ? { ...fighter, position: { x: 1, y: 0 } } : fighter),
      handZones: { a: { cards: [attack], maxSize: 7 }, b: { cards: [defense], maxSize: 7 } },
    };
    const attacked = await executor.executeAttack(
      { gameId: state.gameId, attackerId: 'a', targetId: 'b', cardId: attack.id }, ctx(state),
    );
    expect(attacked.success).toBe(true);
    const defended = await executor.executePlayDefense(
      { gameId: state.gameId, cardId: defense.id }, ctx(attacked.gameState!, 'b'),
    );
    expect(defended.success).toBe(true);
    const open = deserializeGameState(serializeGameState(defended.gameState!));
    expect(head(open)).toMatchObject({ mode: 'NUMBER', numberChoice: 'PREDICT_ATTACK', playerId: 'b' });
    expect(GameStateService.prototype.filterPrivateData(open, 'a').metadata.combatInfo?.defenderCardId).toBe(defense.id);
    expect(GameStateService.prototype.filterPrivateData(open, 'b').metadata.combatInfo?.attackerCardId).toBeUndefined();
    const answered = await executor.executeResolvePendingEffect(
      { gameId: state.gameId, effectId: head(open).id, optionIndex: prediction }, ctx(open, 'b'),
    );
    expect(answered.success).toBe(true);
    const resolved = await executor.executeResolveCombat(
      { gameId: state.gameId }, ctx(deserializeGameState(serializeGameState(answered.gameState!))),
    );
    expect(resolved.success).toBe(true);
    expect(resolved.gameState!.fighters.find(fighter => fighter.id === 'b')!.health).toBe(health);
    expect(resolved.gameState!.metadata.lastCombat?.attackerCardCancelled).toBe(cancelled);
  });
});
