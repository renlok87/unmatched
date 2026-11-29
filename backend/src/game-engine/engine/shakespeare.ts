import { EffectTarget, EffectTiming, EffectType, type Card, type CardEffect } from '../models/card.model';
import type { EffectContext, GameState } from '../models/game-state.model';

const SYLLABLES: Record<string, number> = {
  horror: 2, 'once more unto the breach': 6, deceive: 2, revise: 2,
  'my kingdom for a horse': 6, again: 2, alas: 2, 'places, places!': 4,
  'the ides of march': 4, 'all are punished': 4, 'et tu, brute?': 4, 'such sweet sorrow': 4,
};

function syllables(card: Card): number {
  return SYLLABLES[(card.nameEn ?? card.name).trim().toLowerCase()] ?? 0;
}

export function shakespeareSyllableCount(cards: readonly Card[]): number {
  return cards.reduce((sum, item) => sum + syllables(item), 0);
}

export function shakespeareLine(state: GameState, playerId: string): readonly Card[] {
  return state.metadata.shakespeareLines?.[playerId] ?? [];
}

export function setShakespeareLine(state: GameState, playerId: string, cards: readonly Card[]): GameState {
  return { ...state, metadata: { ...state.metadata, shakespeareLines: { ...state.metadata.shakespeareLines, [playerId]: cards } } };
}

export function addToShakespeareLine(state: GameState, context: EffectContext): GameState {
  const { playerId, card } = context;
  if (!state.fighters.some(fighter => fighter.ownerId === playerId && (fighter.heroSlug ?? fighter.heroId) === 'shakespeare')) return state;
  const discard = state.discardPiles[playerId] ?? [];
  if (!syllables(card) || !discard.some(item => item.id === card.id)) return state;
  const line = [...shakespeareLine(state, playerId), card];
  const withoutCard = { ...state, discardPiles: { ...state.discardPiles, [playerId]: discard.filter(item => item.id !== card.id) } };
  const count = shakespeareSyllableCount(line);
  if (count < 10) return setShakespeareLine(withoutCard, playerId, line);
  if (count > 10 || state.phase === 'GAME_OVER') {
    return flushShakespeareLine(setShakespeareLine(withoutCard, playerId, line), playerId);
  }
  return {
    ...withoutCard,
    metadata: { ...withoutCard.metadata,
      shakespeareLines: { ...withoutCard.metadata.shakespeareLines, [playerId]: line },
      shakespeareCompletions: {
        ...withoutCard.metadata.shakespeareCompletions,
        [playerId]: (withoutCard.metadata.shakespeareCompletions?.[playerId] ?? 0) + 1,
      },
      lineCompletions: [...(withoutCard.metadata.lineCompletions ?? []), context],
    },
  };
}

export function flushShakespeareLine(state: GameState, playerId: string): GameState {
  return setShakespeareLine({ ...state, discardPiles: { ...state.discardPiles,
    [playerId]: [...(state.discardPiles[playerId] ?? []), ...shakespeareLine(state, playerId)],
  } }, playerId, []);
}

export function shakespeareCompletionEffects(state: GameState, context: EffectContext): readonly CardEffect[] {
  const { playerId, card } = context;
  if ((card.nameEn ?? card.name).toLowerCase() === 'horror') return [{
    id: `${card.id}-completion`, type: EffectType.DAMAGE, target: EffectTarget.OPPOSING_FIGHTER,
    value: Math.max(0, shakespeareLine(state, playerId).length - 1), timing: EffectTiming.LINE_COMPLETION,
  }];
  return (card.effects ?? []).filter(effect => effect.timing === EffectTiming.LINE_COMPLETION);
}
