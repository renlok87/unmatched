import { EffectTarget, EffectTiming, EffectType, type CardEffect } from '../models/card.model';
import { FighterType, type Fighter } from '../models/fighter.model';
import type { GameState, PendingEffect } from '../models/game-state.model';
import { isLivingFighter } from '../movement/traversal';
import { stateShuffle } from './rng';

const miseries = {
  hope: { label: 'Надежда', feathers: 0 },
  confusion: { label: 'Смятение', feathers: 0 },
  woe: { label: 'Горе', feathers: 0 },
  greed: { label: 'Алчность', feathers: 1 },
  toil: { label: 'Тяготы', feathers: 1 },
  pain: { label: 'Боль', feathers: 1 },
  misfortune: { label: 'Несчастье', feathers: 2 },
} as const;
type Misery = keyof typeof miseries;
const allMiseries = Object.keys(miseries) as Misery[];
export interface PandoraBox {
  readonly remaining: readonly Misery[];
  readonly revealed: readonly Misery[];
}
export type PandoraChoice = 'OPEN' | 'REVEAL_OR_STOP' | 'DAMAGE';

function pandoraForTurn(state: GameState): Fighter | undefined {
  return state.fighters.find(fighter => fighter.ownerId === state.currentTurnPlayerId &&
    fighter.type === FighterType.HERO && (fighter.heroSlug ?? fighter.heroId) === 'pandora' && isLivingFighter(fighter));
}

function storeBox(state: GameState, playerId: string, box: PandoraBox): GameState {
  return { ...state, metadata: { ...state.metadata, pandoraBoxes: { ...state.metadata.pandoraBoxes, [playerId]: box } } };
}

function shuffleBox(state: GameState, playerId: string): GameState {
  const shuffled = stateShuffle(state, allMiseries);
  return storeBox(shuffled.state, playerId, { remaining: shuffled.items, revealed: [] });
}

function boxPrompt(state: GameState, playerId: string, box: PandoraBox, kind: PandoraChoice): PendingEffect {
  const last = box.revealed.at(-1);
  const feathers = box.revealed.reduce((total, key) => total + miseries[key].feathers, 0);
  const next = last === 'hope' ? box.remaining[0] : undefined;
  const text = kind === 'OPEN' ? 'Откройте ящик Пандоры'
    : `Открыто: ${last && miseries[last].label}. Перья: ${feathers}. Карты: ${box.revealed.length}`;
  const labels = kind === 'OPEN' ? ['Открыть'] : kind === 'DAMAGE'
    ? [`Пандора получает ${box.revealed.length} урона`] : ['Остановиться',
      next ? `Открыть «${miseries[next].label}»` : 'Открыть ещё одну карту'];
  return {
    id: `pandora:${playerId}:${state.turnCount}:${state.sequenceNumber}:${kind}`, playerId, type: 'CHOOSE_ONE',
    pandoraChoice: kind, text, options: labels.map((label, index) => ({ label, index })),
  };
}

export function startPandoraTurn(state: GameState): GameState {
  const pandora = pandoraForTurn(state);
  if (!pandora) return state;
  const playerId = pandora.ownerId;
  const next = state.metadata.pandoraBoxes?.[playerId] ? state : shuffleBox(state, playerId);
  const pending = boxPrompt(next, playerId, next.metadata.pandoraBoxes![playerId], 'OPEN');
  return { ...next, metadata: { ...next.metadata, pendingEffects: [...(next.metadata.pendingEffects ?? []), pending] } };
}

export function endPandoraTurn(state: GameState): GameState {
  const pandora = pandoraForTurn(state);
  return pandora ? shuffleBox(state, pandora.ownerId) : state;
}

export function resolvePandoraChoice(
  state: GameState, playerId: string, choice: PandoraChoice, index: number,
): { state: GameState; effects: CardEffect[]; prompt?: PendingEffect } | null {
  const pandora = pandoraForTurn(state);
  const box = state.metadata.pandoraBoxes?.[playerId];
  if (!pandora || pandora.ownerId !== playerId || !box) return null;
  const effect = (name: string, entry: Omit<CardEffect, 'id' | 'timing'>): CardEffect =>
    ({ id: `pandora:${name}:${state.sequenceNumber}`, timing: EffectTiming.TURN_START, ...entry });
  if (choice === 'DAMAGE') {
    return { state, effects: [effect('feathers', {
      type: EffectType.DAMAGE, target: EffectTarget.SELF, value: box.revealed.length,
    })] };
  }
  if (choice === 'REVEAL_OR_STOP' && index === 0) return { state, effects: [] };
  const [misery, ...remaining] = box.remaining;
  if (!misery) return null;
  const revealed = [...box.revealed, misery];
  const nextBox = { remaining, revealed };
  const next = storeBox(state, playerId, nextBox);
  const effects: CardEffect[] = [];
  if (misery === 'greed') effects.push(effect(misery, { type: EffectType.DRAW_CARD, value: 1 }));
  if (misery === 'pain') effects.push(effect(misery, {
    type: EffectType.DAMAGE, target: EffectTarget.ENEMIES_ADJACENT_TO_SELF, value: 1,
  }));
  if (misery === 'toil') effects.push(effect(misery, {
    type: EffectType.TURN_ATTACK_BONUS, target: EffectTarget.SELF, value: 1,
  }));
  if (misery === 'confusion') effects.push(effect(misery, {
    type: EffectType.MOVE, target: EffectTarget.SELF, value: 1, optional: true,
  }));
  if (misery === 'woe') effects.push(effect(misery, {
    type: EffectType.RETURN_DEFEATED, fighterName: 'Kakodaemon', zoneFighterName: 'Pandora',
    optional: false, repositionIfAllAlive: true,
  }));
  const total = revealed.reduce((sum, key) => sum + miseries[key].feathers, 0);
  const prompt = total >= 3 ? boxPrompt(next, playerId, nextBox, 'DAMAGE')
    : remaining.length ? boxPrompt(next, playerId, nextBox, 'REVEAL_OR_STOP') : undefined;
  return { state: next, effects, prompt };
}
