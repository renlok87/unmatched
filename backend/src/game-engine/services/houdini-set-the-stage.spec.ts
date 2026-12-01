/**
 * TBUG-002 regressions: Harry Houdini "Set the Stage" (STACK_FROM_HAND)
 * ghost-card leakage into pendingEffects[0].revealedCards + empty-hand deadlock,
 * plus scheme card-conservation regressions (Little Red, Loki, Ancient Leshen,
 * The Wayward Sisters).
 */
import type { Card, GameState, HandCard, PendingEffect } from '../models';
import { CardType, EffectType, FighterType, GamePhase } from '../models';
import { s03Card, s03Engine, s03Fixture } from '../../test/fixtures/s03-engine.fixture';
import { parseCardEffectTexts, type CardEffectTexts } from '../effects/effect-text-parser';
import { basketSymbol } from '../engine/little-red-basket';

const { executor, effects } = s03Engine({ abilities: true });

const ctx = (state: GameState, userId = 'a') => ({
  userId,
  gameId: state.gameId,
  currentState: state,
  now: new Date('2026-12-01T12:00:00.000Z'),
});

function mkCard(
  id: string,
  name: string,
  stats: Partial<Card> = {},
  texts: CardEffectTexts = {},
): HandCard {
  const parsed = Object.keys(texts).length ? parseCardEffectTexts(texts, id) : { effects: [], unsupported: [] };
  expect(parsed.unsupported).toEqual([]);
  return {
    ...s03Card(id),
    cardId: id,
    name,
    nameEn: name,
    nameRu: name,
    effects: parsed.effects,
    isVisible: true,
    ...stats,
  };
}

function setTheStage(id = 'set-the-stage::1'): HandCard {
  return mkCard(
    id,
    'Set the Stage',
    {
      cardType: CardType.SCHEME,
      bannerName: 'Bess',
      boostValue: 2,
      text: 'Draw 3 cards. Then, put a card in your hand on top of your deck. ',
    },
    {
      fullText: 'Draw 3 cards. Then, put a card in your hand on top of your deck. ',
      boost: "BOOSTED WITH: Look at an opponent's hand and choose a card for them to discard.",
    },
  );
}

function allCardIds(state: GameState): string[] {
  const ids: string[] = [];
  for (const hand of Object.values(state.handZones)) {
    ids.push(...hand.cards.map((c) => c.id));
  }
  for (const deck of Object.values(state.decks)) {
    ids.push(...deck.drawPile.map((c) => c.id));
  }
  for (const pile of Object.values(state.discardPiles)) {
    ids.push(...(pile ?? []).map((c) => c.id));
  }
  for (const ongoing of Object.values(state.metadata.ongoingSchemes ?? {})) {
    ids.push(...(ongoing ?? []).map((c) => c.id));
  }
  for (const cauldron of Object.values(state.metadata.cauldrons ?? {})) {
    ids.push(...(cauldron ?? []).map((c) => c.id));
  }
  return ids;
}

function expectCardConservation(before: GameState, after: GameState): void {
  const beforeIds = allCardIds(before).sort();
  const afterIds = allCardIds(after).sort();
  expect(afterIds).toEqual(beforeIds);
  expect(new Set(afterIds).size).toBe(afterIds.length);
}

function houdiniState(opts: {
  hand: HandCard[];
  drawPile: Card[];
  heroHp?: number;
  bessHp?: number;
  actions?: number;
}): GameState {
  const base = s03Fixture(0, opts.actions ?? 2);
  const fighters = base.fighters.map((f) => {
    if (f.id === 'a') {
      return {
        ...f,
        heroId: 'harry-houdini',
        heroSlug: 'harry-houdini',
        name: 'Harry Houdini',
        health: opts.heroHp ?? 14,
        maxHealth: 14,
        hasSidekick: true,
      };
    }
    if (f.id === 'helper') {
      return {
        ...f,
        heroId: 'harry-houdini',
        heroSlug: 'harry-houdini',
        name: 'Bess',
        type: FighterType.MINION,
        health: opts.bessHp ?? 5,
        maxHealth: 5,
      };
    }
    return f;
  });
  return {
    ...base,
    fighters,
    decks: {
      ...base.decks,
      a: {
        cards: [...opts.hand, ...opts.drawPile],
        drawPile: opts.drawPile,
        topCard: opts.drawPile[0],
      },
    },
    handZones: {
      ...base.handZones,
      a: { cards: opts.hand, maxSize: 7 },
    },
    discardPiles: { a: [], b: [] },
  };
}

describe('TBUG-002: Harry Houdini Set the Stage (STACK_FROM_HAND)', () => {
  it('excludes the played scheme from revealedCards and lets revealedCards[0] stack onto the deck', async () => {
    const scheme = setTheStage('stage::1');
    const keep = mkCard('keep::1', 'All Part of the Show', { cardType: CardType.ATTACK, attackValue: 3 });
    const draws = ['d1', 'd2', 'd3', 'd4'].map((id) => mkCard(id, `Draw ${id}`));
    const start = houdiniState({ hand: [scheme, keep], drawPile: draws });

    const played = await executor.executePlayScheme({ gameId: start.gameId, cardId: scheme.id }, ctx(start));
    expect(played.success).toBe(true);
    const open = played.gameState!;
    expectCardConservation(start, open);

    // Scheme is already out of hand and in discard.
    expect(open.handZones.a.cards.map((c) => c.id)).toEqual(['keep::1', 'd1', 'd2', 'd3']);
    expect(open.discardPiles.a.map((c) => c.id)).toEqual([scheme.id]);

    // Pending STACK_FROM_HAND reveals ONLY cards currently in hand (never the played scheme!).
    const pending = open.metadata.pendingEffects?.[0];
    expect(pending).toMatchObject({
      type: 'REVEALED_CARD_CHOICE',
      cardChoice: 'STACK_FROM_HAND',
      playerId: 'a',
      cardOwnerId: 'a',
      value: 1,
    });
    const revealedIds = pending!.revealedCards!.map((c) => c.id);
    expect(revealedIds).not.toContain(scheme.id);
    expect(revealedIds).toEqual(['keep::1', 'd1', 'd2', 'd3']);

    // Picking revealedCards[0] succeeds and puts it on top of the deck.
    const resolved = await executor.executeResolvePendingEffect(
      { gameId: open.gameId, effectId: pending!.id, cardIds: [revealedIds[0]] },
      ctx(open),
    );
    expect(resolved.success).toBe(true);
    const after = resolved.gameState!;
    expectCardConservation(start, after);
    expect(after.metadata.pendingEffects ?? []).toHaveLength(0);
    expect(after.decks.a.drawPile[0].id).toBe(revealedIds[0]);
    expect(after.handZones.a.cards.map((c) => c.id)).toEqual(['d1', 'd2', 'd3']);
    expect(after.discardPiles.a.map((c) => c.id)).toEqual([scheme.id]);
  });

  it('does not deadlock when played with an empty deck and no other cards in hand', async () => {
    const scheme = setTheStage('stage::only');
    const start = houdiniState({ hand: [scheme], drawPile: [], heroHp: 14, bessHp: 5, actions: 2 });

    const played = await executor.executePlayScheme({ gameId: start.gameId, cardId: scheme.id }, ctx(start));
    expect(played.success).toBe(true);
    const after = played.gameState!;
    expectCardConservation(start, after);

    // 3 exhausted draws deal 6 damage: Houdini 14 -> 8, Bess 5 -> 0 (defeated).
    expect(after.phase).toBe(GamePhase.ACTION_MANEUVER);
    expect(after.fighters.find((f) => f.id === 'a')!.health).toBe(8);
    expect(after.fighters.find((f) => f.id === 'helper')!.isDefeated).toBe(true);
    // No unresolvable STACK_FROM_HAND pending is opened.
    expect(after.metadata.pendingEffects ?? []).toHaveLength(0);
    expect(after.handZones.a.cards).toHaveLength(0);
    expect(after.discardPiles.a.map((c) => c.id)).toEqual([scheme.id]);
    expect(after.metadata.actionsRemaining).toBe(1);
  });

  it('defense-in-depth in openHandChoice filters context.card.id even if called directly while card is still in hand', async () => {
    const scheme = setTheStage('stage::direct');
    const start = houdiniState({ hand: [scheme], drawPile: [], heroHp: 14, bessHp: 5 });

    const direct = await effects.executeOnPlayEffects(start, scheme, 'a');
    expect(direct.state.metadata.pendingEffects ?? []).toHaveLength(0);

    const withOther = houdiniState({
      hand: [scheme, mkCard('other::1', 'Other Card')],
      drawPile: [],
      heroHp: 14,
      bessHp: 5,
    });
    const directWithOther = await effects.executeOnPlayEffects(withOther, scheme, 'a');
    const pending = directWithOther.state.metadata.pendingEffects?.[0];
    expect(pending?.cardChoice).toBe('STACK_FROM_HAND');
    expect(pending?.revealedCards?.map((c) => c.id)).toEqual(['other::1']);
  });

  it('buildSystemPendingFallback intersects revealedCards with current hand for STACK_FROM_HAND and BOTTOM_AND_DRAW', async () => {
    const ghost = setTheStage('stage::ghost');
    const live = mkCard('live::1', 'Live Card');
    const base = houdiniState({ hand: [live], drawPile: [] });
    const stateWithDiscard: GameState = {
      ...base,
      discardPiles: { a: [ghost], b: [] },
    };

    for (const cardChoice of ['STACK_FROM_HAND', 'BOTTOM_AND_DRAW'] as const) {
      const stalePending: PendingEffect = {
        id: `stale-${cardChoice}`,
        type: 'REVEALED_CARD_CHOICE',
        cardChoice,
        playerId: 'a',
        cardOwnerId: 'a',
        value: 1,
        revealedCards: [ghost, live],
      };
      const fallback = await executor.buildSystemPendingFallback(stalePending, stateWithDiscard);
      expect(fallback).toEqual({ cardIds: ['live::1'] });

      // When only the ghost card was in revealedCards, fallback returns null rather than selecting it.
      const onlyGhost: PendingEffect = { ...stalePending, revealedCards: [ghost] };
      expect(await executor.buildSystemPendingFallback(onlyGhost, stateWithDiscard)).toBeNull();
    }

    // Resolving a stale STACK_FROM_HAND using the fallback succeeds cleanly.
    const staleOpen: GameState = {
      ...stateWithDiscard,
      metadata: {
        ...stateWithDiscard.metadata,
        pendingEffects: [{
          id: 'stale-stack',
          type: 'REVEALED_CARD_CHOICE',
          cardChoice: 'STACK_FROM_HAND',
          playerId: 'a',
          cardOwnerId: 'a',
          value: 1,
          revealedCards: [ghost, live],
        }],
      },
    };
    const fb = await executor.buildSystemPendingFallback(staleOpen.metadata.pendingEffects![0], staleOpen);
    const resolved = await executor.executeResolvePendingEffect(
      { gameId: staleOpen.gameId, effectId: 'stale-stack', ...fb },
      ctx(staleOpen),
    );
    expect(resolved.success).toBe(true);
    expect(resolved.gameState!.decks.a.drawPile[0].id).toBe('live::1');
  });
});

describe('TBUG-002 regressions: scheme card conservation for Little Red, Loki, Ancient Leshen, Wayward Sisters', () => {
  it('Little Red: Never Leave the Path preserves WILD basket until choice resolves, then flips to PELT', async () => {
    const path = mkCard(
      'lr-path::1',
      'Never Leave the Path 🐺',
      { cardType: CardType.SCHEME, bannerName: 'Little Red' },
      {
        fullText:
          "🐺 Place Little Red in any space. Gain 1 action. ⚔️ Deal 2 damage to each opposing fighter in Little Red's zone. 🌹 Draw 3 cards.",
      },
    );
    const draws = ['d1', 'd2', 'd3'].map((id) => mkCard(id, `Draw ${id}`));
    const base = s03Fixture(0, 1);
    const start: GameState = {
      ...base,
      fighters: base.fighters.map((f) =>
        f.id === 'a'
          ? { ...f, heroId: 'little-red', heroSlug: 'little-red', name: 'Little Red' }
          : f,
      ),
      decks: { ...base.decks, a: { cards: [path, ...draws], drawPile: draws, topCard: draws[0] } },
      handZones: { ...base.handZones, a: { cards: [path], maxSize: 7 } },
      discardPiles: { a: [], b: [] },
    };

    const played = await executor.executePlayScheme({ gameId: start.gameId, cardId: path.id }, ctx(start));
    expect(played.success).toBe(true);
    const open = played.gameState!;
    expectCardConservation(start, open);
    expect(basketSymbol(open, 'a')).toBe('WILD');
    expect(open.metadata.pendingEffects?.[0]?.type).toBe('CHOOSE_ONE');

    const chosen = await executor.executeResolvePendingEffect(
      { gameId: open.gameId, effectId: open.metadata.pendingEffects![0].id, optionIndex: 2 },
      ctx(open),
    );
    expect(chosen.success).toBe(true);
    expectCardConservation(start, chosen.gameState!);
    expect(basketSymbol(chosen.gameState!, 'a')).toBe('PELT');
    expect(chosen.gameState!.handZones.a.cards.map((c) => c.id)).toEqual(['d1', 'd2', 'd3']);
  });

  it('Little Red: recoverPlayedOrBasketTop in combat still offers played card and basket top cleanly', async () => {
    const hands = mkCard(
      'lr-hands::1',
      'What Large Hands You Have 🐺',
      { cardType: CardType.VERSATILE, attackValue: 2, defenseValue: 2, bannerName: 'Little Red' },
      {
        after: 'You may return this card to your hand. 🌹 Instead, you may return the top card of your discard pile to your hand.',
      },
    );
    const rose = mkCard('lr-rose::1', 'Once Upon a Time 🌹', { cardType: CardType.VERSATILE });
    const oppAtk = mkCard('opp-atk::1', 'Strike', { cardType: CardType.ATTACK, attackValue: 2 });
    const base = s03Fixture(0, 2);
    const start: GameState = {
      ...base,
      currentTurnPlayerId: 'b',
      fighters: base.fighters.map((f) => {
        if (f.id === 'a') return { ...f, heroId: 'little-red', heroSlug: 'little-red', name: 'Little Red' };
        if (f.id === 'b') return { ...f, position: { x: 1, y: 0 } };
        return f;
      }),
      decks: {
        a: { cards: [hands, rose], drawPile: [] },
        b: { cards: [oppAtk], drawPile: [] },
      },
      handZones: {
        a: { cards: [hands], maxSize: 7 },
        b: { cards: [oppAtk], maxSize: 7 },
      },
      discardPiles: { a: [rose], b: [] },
    };

    const atk = await executor.executeAttack(
      { gameId: start.gameId, attackerId: 'b', targetId: 'a', cardId: oppAtk.id },
      ctx(start, 'b'),
    );
    expect(atk.success).toBe(true);
    const def = await executor.executePlayDefense(
      { gameId: start.gameId, cardId: hands.id },
      ctx(atk.gameState!, 'a'),
    );
    expect(def.success).toBe(true);
    const res = await executor.executeResolveCombat({ gameId: start.gameId }, ctx(def.gameState!, 'b'));
    expect(res.success).toBe(true);
    const pending = res.gameState!.metadata.pendingEffects?.[0];
    expect(pending?.type).toBe('REVEALED_CARD_CHOICE');
    expect(pending?.revealedCards?.map((c) => c.id)).toEqual([hands.id, rose.id]);

    const recovered = await executor.executeResolvePendingEffect(
      { gameId: start.gameId, effectId: pending!.id, cardIds: [rose.id] },
      ctx(res.gameState!, 'a'),
    );
    expect(recovered.success).toBe(true);
    expectCardConservation(start, recovered.gameState!);
    expect(recovered.gameState!.handZones.a.cards.map((c) => c.id)).toEqual([rose.id]);
    expect(recovered.gameState!.discardPiles.a.map((c) => c.id)).toEqual([hands.id]);
  });

  it('Loki: Trick scheme routes to opponent hand when played by Loki and to Loki discard when played by borrower', async () => {
    const trick = mkCard('loki-trick::1', "Trick: Svadilfari's Lure", {
      cardType: CardType.SCHEME,
      bannerName: 'Any',
    });
    const base = s03Fixture(0, 2);
    const start: GameState = {
      ...base,
      fighters: base.fighters.map((f) =>
        f.id === 'a' ? { ...f, heroId: 'loki', heroSlug: 'loki', name: 'Loki' } : f,
      ),
      decks: {
        ...base.decks,
        a: { cards: [trick], drawPile: [] },
        b: { cards: [], drawPile: [] },
      },
      handZones: {
        a: { cards: [trick], maxSize: 7 },
        b: { cards: [], maxSize: 7 },
      },
      discardPiles: { a: [], b: [] },
    };

    const playedByLoki = await executor.executePlayScheme(
      { gameId: start.gameId, cardId: trick.id },
      ctx(start, 'a'),
    );
    expect(playedByLoki.success).toBe(true);
    expectCardConservation(start, playedByLoki.gameState!);
    expect(playedByLoki.gameState!.handZones.a.cards).toHaveLength(0);
    expect(playedByLoki.gameState!.handZones.b.cards.map((c) => c.id)).toEqual([trick.id]);
    expect(playedByLoki.gameState!.discardPiles.a).toHaveLength(0);

    const bTurn: GameState = {
      ...playedByLoki.gameState!,
      currentTurnPlayerId: 'b',
      phase: GamePhase.ACTION_MANEUVER,
      metadata: { ...playedByLoki.gameState!.metadata, actionsRemaining: 2 },
    };
    const playedByBorrower = await executor.executePlayScheme(
      { gameId: bTurn.gameId, cardId: trick.id },
      ctx(bTurn, 'b'),
    );
    expect(playedByBorrower.success).toBe(true);
    expectCardConservation(start, playedByBorrower.gameState!);
    expect(playedByBorrower.gameState!.handZones.b.cards).toHaveLength(0);
    expect(playedByBorrower.gameState!.discardPiles.b).toHaveLength(0);
    expect(playedByBorrower.gameState!.discardPiles.a.map((c) => c.id)).toEqual([trick.id]);
  });

  it('Ancient Leshen: ONGOING_SCHEME stays only in ongoingSchemes without duplicating in hand or discard', async () => {
    const pack = mkCard(
      'leshen-pack::1',
      'Strength of the pack',
      { cardType: CardType.SCHEME, bannerName: 'Ancient Leshen', boostValue: 1 },
      {
        fullText: "Summon a Wolf in the Leshen's zone.",
        ongoing:
          "At the start of your turn, the Leshen recovers 1 health.\nDiscard this card at the end of your turn if there are no Wolves in the Leshen's zone.",
      },
    );
    const base = s03Fixture(0, 2);
    const start: GameState = {
      ...base,
      fighters: base.fighters.map((f) => {
        if (f.id === 'a') {
          return { ...f, heroId: 'ancient-leshen', heroSlug: 'ancient-leshen', name: 'Ancient Leshen' };
        }
        if (f.id === 'helper') {
          return {
            ...f,
            heroId: 'ancient-leshen',
            heroSlug: 'ancient-leshen',
            name: 'Wolf',
            health: 0,
            maxHealth: 1,
            isDefeated: true,
          };
        }
        return f;
      }),
      decks: { ...base.decks, a: { cards: [pack], drawPile: [] }, b: { cards: [], drawPile: [] } },
      handZones: { a: { cards: [pack], maxSize: 7 }, b: { cards: [], maxSize: 7 } },
      discardPiles: { a: [], b: [] },
    };

    const played = await executor.executePlayScheme({ gameId: start.gameId, cardId: pack.id }, ctx(start));
    expect(played.success).toBe(true);
    const after = played.gameState!;
    expectCardConservation(start, after);
    expect(after.handZones.a.cards).toHaveLength(0);
    expect(after.discardPiles.a).toHaveLength(0);
    expect(after.metadata.ongoingSchemes?.a?.map((c) => c.id)).toEqual([pack.id]);
  });

  it('The Wayward Sisters: played scheme routes cleanly to the cauldron without duplication', async () => {
    const scheme = mkCard('sisters-scheme::1', 'Double, Double', {
      cardType: CardType.SCHEME,
      bannerName: 'Any',
      effects: [{ id: 'e1', timing: 'ON_PLAY' as never, type: EffectType.GAIN_ACTION, value: 1 }],
    });
    const base = s03Fixture(0, 2);
    const start: GameState = {
      ...base,
      fighters: base.fighters.map((f) =>
        f.id === 'a'
          ? { ...f, heroId: 'the-wayward-sisters', heroSlug: 'the-wayward-sisters', name: 'Wayward Sister 1' }
          : f,
      ),
      decks: { a: { cards: [scheme], drawPile: [] }, b: { cards: [], drawPile: [] } },
      handZones: { a: { cards: [scheme], maxSize: 7 }, b: { cards: [], maxSize: 7 } },
      discardPiles: { a: [], b: [] },
    };

    const played = await executor.executePlayScheme({ gameId: start.gameId, cardId: scheme.id }, ctx(start));
    expect(played.success).toBe(true);
    const after = played.gameState!;
    expectCardConservation(start, after);
    expect(after.handZones.a.cards).toHaveLength(0);
    expect(after.discardPiles.a).toHaveLength(0);
    expect(after.metadata.cauldrons?.a?.map((c) => c.id)).toEqual([scheme.id]);
  });
});
