import type { Fighter, Position } from '../models/fighter.model';
import { FighterType } from '../models/fighter.model';
import type { GameState, PendingEffect } from '../models/game-state.model';
import { isCellPassable, isFreeEndpoint, isLivingFighter } from '../movement/traversal';
import { neighbours } from './board-topology';

export const WUKONG_SLUG = 'sun-wukong';

export function availableClone(state: GameState, hero: Fighter): Fighter | undefined {
  return state.fighters.find(fighter =>
    fighter.ownerId === hero.ownerId && fighter.heroSlug === WUKONG_SLUG &&
    fighter.type === FighterType.MINION && !isLivingFighter(fighter));
}

export function openWukongTurnChoice(state: GameState): GameState {
  const hero = state.fighters.find(fighter =>
    fighter.ownerId === state.currentTurnPlayerId && fighter.heroSlug === WUKONG_SLUG &&
    fighter.type === FighterType.HERO && isLivingFighter(fighter));
  if (!hero) return state;

  const clone = availableClone(state, hero);
  if (!clone) return state;
  const allowedCells = neighbours(state.boardState, hero.position).filter(position =>
    isCellPassable(state.boardState.cells[position.y]?.[position.x]) &&
    isFreeEndpoint(state, clone.id, position));
  if (!allowedCells.length) return state;

  const pending: PendingEffect = {
    id: `wukong-summon:${hero.id}:${state.sequenceNumber}`,
    type: 'PLACE',
    playerId: hero.ownerId,
    fighterIds: [clone.id],
    restoreFullHealth: true,
    optional: true,
    anchor: hero.position,
    allowedCells,
    wukongSummon: { heroId: hero.id, cloneId: clone.id },
    text: 'Призвать клона на соседнюю клетку за 1 ОЗ',
  };
  return {
    ...state,
    metadata: { ...state.metadata, pendingEffects: [...(state.metadata.pendingEffects ?? []), pending] },
  };
}

export function reviveClone(clone: Fighter, position: Position): Fighter {
  return { ...clone, position, health: clone.maxHealth, isDefeated: false, effects: [] };
}
