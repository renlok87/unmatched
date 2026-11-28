import type { GameState, PendingEffect } from '../models/game-state.model';
import { FighterType, type Fighter } from '../models/fighter.model';
import { isLivingFighter } from '../movement/traversal';

export const JEKYLL = 'Dr. Jekyll';
export const HYDE = 'Mr. Hyde';

export function isJekyllHyde(fighter: Pick<Fighter, 'heroId' | 'heroSlug' | 'type'>): boolean {
  return fighter.type === FighterType.HERO && (fighter.heroSlug ?? fighter.heroId) === 'jekyll-hyde';
}

export function setJekyllForm(state: GameState, fighterId: string, form: typeof JEKYLL | typeof HYDE): GameState {
  return { ...state, fighters: state.fighters.map(fighter =>
    fighter.id === fighterId && isJekyllHyde(fighter) && isLivingFighter(fighter)
      ? { ...fighter, name: form }
      : fighter),
  };
}

export function openJekyllTurnChoice(state: GameState): GameState {
  const fighter = state.fighters.find(f => f.ownerId === state.currentTurnPlayerId && isJekyllHyde(f) && isLivingFighter(f));
  if (!fighter) return state;
  const forms = fighter.name === HYDE ? [HYDE, JEKYLL] : [JEKYLL, HYDE];
  const pending: PendingEffect = {
    id: `jekyll-form:${fighter.id}:${state.turnCount}:${state.sequenceNumber}`,
    type: 'CHOOSE_ONE', playerId: fighter.ownerId, jekyllFighterId: fighter.id,
    text: 'Выберите форму',
    options: forms.map((label, index) => ({ index, label })),
  };
  return { ...state, metadata: { ...state.metadata, pendingEffects: [...(state.metadata.pendingEffects ?? []), pending] } };
}
