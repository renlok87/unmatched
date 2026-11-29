import { isAdjacent } from './board-topology';
import { adjustExpansionCounter, expansionCounter, type ExpansionCounter } from './expansion-counters';
import { damageOrOfferArchers } from './fighter-damage';
import { FighterType, type Fighter } from '../models/fighter.model';
import { getActionsRemaining, type GameState, type PendingEffect } from '../models/game-state.model';
import { isLivingFighter } from '../movement/traversal';
import { endPandoraTurn, startPandoraTurn } from './pandora';

export type ExpansionTurnChoice = 'blackbeard-action' | 'jill-gadget';

function heroFor(state: GameState, playerId: string, slug: string): Fighter | undefined {
  return state.fighters.find(fighter => fighter.ownerId === playerId &&
    fighter.type === FighterType.HERO && (fighter.heroSlug ?? fighter.heroId) === slug &&
    isLivingFighter(fighter));
}

export function expansionCounterFor(state: GameState, playerId: string, counter: ExpansionCounter): number {
  const hero = heroFor(state, playerId, counter === 'doubloons' ? 'blackbeard' : 'nikola-tesla');
  return hero ? expansionCounter(hero, counter) : 0;
}

export function changeExpansionCounter(
  state: GameState, playerId: string, counter: ExpansionCounter, delta: number,
): GameState | null {
  const hero = heroFor(state, playerId, counter === 'doubloons' ? 'blackbeard' : 'nikola-tesla');
  if (!hero || expansionCounter(hero, counter) + delta < 0) return null;
  return { ...state, fighters: state.fighters.map(fighter =>
    fighter.id === hero.id ? adjustExpansionCounter(fighter, counter, delta) : fighter) };
}

export function endExpansionTurn(state: GameState): GameState {
  return endPandoraTurn(changeExpansionCounter(state, state.currentTurnPlayerId, 'teslaCoils', 1) ?? state);
}

export function startExpansionTurn(state: GameState): GameState {
  const playerId = state.currentTurnPlayerId;
  const tesla = heroFor(state, playerId, 'nikola-tesla');
  if (tesla && expansionCounter(tesla, 'teslaCoils') === 2) {
    let next = state;
    const targets = state.fighters.filter(fighter => fighter.ownerId !== playerId &&
      isLivingFighter(fighter) && isAdjacent(state.boardState, tesla.position, fighter.position));
    for (const fighter of targets) {
      next = damageOrOfferArchers(next, fighter.id, 1);
      if (!next.fighters.some(target => target.id === fighter.id && isLivingFighter(target))) continue;
      const choice: PendingEffect = {
        id: `tesla-overflow:${fighter.id}:${state.turnCount}:${state.sequenceNumber}`,
        type: 'MOVE', playerId, fighterIds: [fighter.id], value: 1, optional: true, targetsOpponent: true,
        text: 'Передвиньте соседнего бойца на одну клетку',
      };
      next = { ...next, metadata: { ...next.metadata, pendingEffects: [...(next.metadata.pendingEffects ?? []), choice] } };
    }
    return next;
  }
  const blackbeard = heroFor(state, playerId, 'blackbeard');
  const jill = heroFor(state, playerId, 'dr-jill-trent');
  const choice = blackbeard && expansionCounter(blackbeard, 'doubloons') > 0 ? 'blackbeard-action'
    : jill ? 'jill-gadget' : undefined;
  if (!choice) return startPandoraTurn(state);
  const labels = choice === 'blackbeard-action'
    ? ['Сохранить дублон', 'Потратить дублон и получить действие']
    : ['Гипнолучевой бластер', 'Ультрабиотический тоник'];
  const pending: PendingEffect = {
    id: `${choice}:${playerId}:${state.turnCount}:${state.sequenceNumber}`, type: 'CHOOSE_ONE', playerId,
    expansionTurnChoice: choice, options: labels.map((label, index) => ({ label, index })),
    text: choice === 'blackbeard-action' ? 'Дублоны Чёрной Бороды' : 'Выберите устройство Джилл Трент',
  };
  return { ...state, metadata: { ...state.metadata, pendingEffects: [...(state.metadata.pendingEffects ?? []), pending] } };
}

export function resolveExpansionTurnChoice(
  state: GameState, playerId: string, choice: ExpansionTurnChoice, index: number,
): GameState | null {
  if (state.currentTurnPlayerId !== playerId) return null;
  if (choice === 'blackbeard-action') {
    if (index === 0) return state;
    const spent = changeExpansionCounter(state, playerId, 'doubloons', -1);
    return spent && { ...spent, metadata: { ...spent.metadata, actionsRemaining: getActionsRemaining(spent) + 1 } };
  }
  const jill = heroFor(state, playerId, 'dr-jill-trent');
  if (!jill) return null;
  return { ...state, fighters: state.fighters.map(fighter => fighter.id !== jill.id ? fighter : {
    ...fighter, effects: [...fighter.effects.filter(effect => effect.type !== 'jillGadget'),
      { type: 'jillGadget', value: index, duration: 'permanent' }],
  }) };
}
