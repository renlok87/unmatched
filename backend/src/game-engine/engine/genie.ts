import type { GameState, PendingEffect } from '../models/game-state.model';
import { FighterType } from '../models/fighter.model';
import { isLivingFighter } from '../movement/traversal';

export function openGenieTurnChoice(state: GameState): GameState {
  const playerId = state.currentTurnPlayerId;
  if (!playerId || !(state.handZones[playerId]?.cards.length) ||
      !state.fighters.some(fighter => fighter.ownerId === playerId && fighter.heroSlug === 'the-genie' &&
        fighter.type === FighterType.HERO && isLivingFighter(fighter))) {
    return state;
  }
  const pending: PendingEffect = {
    id: `genie-wish:${playerId}:${state.sequenceNumber}`,
    type: 'DISCARD_CARDS',
    playerId,
    value: 1,
    optional: true,
    gainActionsOnDiscard: 1,
    text: 'Сбросьте карту, чтобы получить 1 действие',
  };
  return {
    ...state,
    metadata: { ...state.metadata, pendingEffects: [...(state.metadata.pendingEffects ?? []), pending] },
  };
}
