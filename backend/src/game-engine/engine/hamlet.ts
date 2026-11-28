import { FighterType, type Fighter } from '../models/fighter.model';
import type { GameState, PendingEffect } from '../models/game-state.model';
import { isLivingFighter } from '../movement/traversal';

const QUESTION = 'hamlet-question';

function playerHamlet(state: GameState, playerId: string): Fighter | undefined {
  return state.fighters.find(fighter =>
    fighter.ownerId === playerId && fighter.type === FighterType.HERO &&
    (fighter.heroSlug ?? fighter.heroId) === 'hamlet' && isLivingFighter(fighter));
}

export function openHamletTurnChoice(state: GameState): GameState {
  const hamlet = playerHamlet(state, state.currentTurnPlayerId);
  if (!hamlet) return state;
  const pending: PendingEffect = {
    id: `${QUESTION}:${hamlet.id}:${state.turnCount}:${state.sequenceNumber}`,
    type: 'CHOOSE_ONE',
    playerId: hamlet.ownerId,
    hamletQuestion: true,
    text: 'Выберите ответ Гамлета',
    options: [{ index: 0, label: 'Быть' }, { index: 1, label: 'Не быть' }],
  };
  return { ...state, metadata: { ...state.metadata, pendingEffects: [...(state.metadata.pendingEffects ?? []), pending] } };
}

export function answerHamletQuestion(state: GameState, playerId: string, notToBe: boolean): GameState | null {
  const hamlet = playerHamlet(state, playerId);
  if (!hamlet || state.currentTurnPlayerId !== playerId) return null;
  const targets = state.fighters.filter(fighter => fighter.ownerId === playerId && isLivingFighter(fighter));
  const pending: PendingEffect[] = notToBe ? [{
    id: `${QUESTION}-damage:${hamlet.id}:${state.turnCount}:${state.sequenceNumber}`,
    type: 'TARGET_FIGHTER', playerId, targetFighterIds: targets.map(fighter => fighter.id),
    damage: 2, text: 'Нанесите 2 урона одному из своих бойцов',
  }] : [];
  return {
    ...state,
    fighters: state.fighters.map(fighter => fighter.id === hamlet.id ? {
      ...fighter,
      effects: [...fighter.effects.filter(effect => effect.source !== QUESTION),
        { type: notToBe ? 'turnAttackBonus' : 'hamletManeuverDraw', duration: 'turn', value: notToBe ? 2 : 1, source: QUESTION }],
    } : fighter),
    metadata: { ...state.metadata, pendingEffects: [...pending, ...(state.metadata.pendingEffects ?? [])] },
  };
}

export function hamletManeuverDraw(state: GameState, playerId: string): number {
  return playerHamlet(state, playerId)?.effects.some(effect => effect.type === 'hamletManeuverDraw') ? 1 : 0;
}
