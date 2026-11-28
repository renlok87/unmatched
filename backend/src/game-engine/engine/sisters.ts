import { EffectTarget, EffectTiming, EffectType, type Card, type CardEffect } from '../models/card.model';
import type { GameState } from '../models/game-state.model';
import { getCellZones } from '../models/board.model';
import { isLivingFighter } from '../movement/traversal';

const SISTERS = 'the-wayward-sisters';
const INGREDIENTS: Record<string, 'bat' | 'snake' | 'lizard'> = {
  'curious familiar': 'bat', 'fire burn and cauldron bubble': 'bat',
  'something wicked this way comes': 'bat', ward: 'bat',
  'pricking of my thumbs': 'snake', 'toil and trouble': 'snake',
  'unnatural remedy': 'snake', 'hurly-burly': 'snake',
  'double, double': 'lizard', prophecy: 'lizard', 'all-seeing familiar': 'lizard', 'the stars align': 'lizard',
};

export function playerUsesCauldron(state: GameState, playerId: string): boolean {
  return state.fighters.some(fighter => fighter.ownerId === playerId && (fighter.heroSlug ?? fighter.heroId) === SISTERS);
}

export function cauldronIngredients(state: GameState, playerId: string): ReadonlySet<string> {
  return new Set((state.metadata.cauldrons?.[playerId] ?? []).flatMap(card => {
    const ingredient = INGREDIENTS[(card.nameEn ?? card.name).trim().toLowerCase()];
    return ingredient ? [ingredient] : [];
  }));
}

export function addToCauldron(state: GameState, playerId: string, card: Card): GameState {
  const pile = state.metadata.cauldrons?.[playerId] ?? [];
  if (pile.some(item => item.id === card.id)) return state;
  return { ...state, metadata: { ...state.metadata, cauldrons: { ...state.metadata.cauldrons, [playerId]: [...pile, card] } } };
}

export function moveCombatCardToCauldron(state: GameState, playerId: string, cardId: string): GameState {
  const discard = state.discardPiles[playerId] ?? [];
  const card = discard.find(item => item.id === cardId);
  if (!card || !playerUsesCauldron(state, playerId)) return state;
  return addToCauldron({ ...state, discardPiles: { ...state.discardPiles, [playerId]: discard.filter(item => item.id !== cardId) } }, playerId, card);
}

export function finishCauldronSpell(state: GameState): GameState {
  const playerId = state.metadata.cauldronSpellOwner;
  if (!playerId) return state;
  const cards = state.metadata.cauldrons?.[playerId] ?? [];
  return { ...state,
    discardPiles: { ...state.discardPiles, [playerId]: [...(state.discardPiles[playerId] ?? []), ...cards] },
    metadata: { ...state.metadata, cauldronSpellOwner: undefined, cauldrons: { ...state.metadata.cauldrons, [playerId]: [] } },
  };
}

const SPELLS = [
  { label: 'Добрать карту и восстановить 1 здоровье', ingredients: ['snake', 'bat'] },
  { label: 'Передвинуть бойца до 3 клеток', ingredients: ['snake', 'lizard'] },
  { label: 'Нанести 1 урон бойцу в общей зоне', ingredients: ['lizard', 'bat'] },
  { label: 'Получить 1 действие', ingredients: ['snake', 'bat', 'lizard'] },
] as const;

export function offerSistersSpell(state: GameState, playerId: string, left = 1, excluded?: number): GameState {
  const free = left === 2 || excluded !== undefined;
  const ingredients = cauldronIngredients(state, playerId);
  const choices = SPELLS.flatMap((spell, index) => index !== excluded &&
    (free || spell.ingredients.every(ingredient => ingredients.has(ingredient))) ? [{ index, label: spell.label }] : []);
  if (!choices.length) return state;
  const options = choices.map(({ label }, index) => ({ index, label }));
  return { ...state, metadata: { ...state.metadata, pendingEffects: [...(state.metadata.pendingEffects ?? []), {
    id: `sisters-spell:${state.sequenceNumber}:${playerId}:${left}`,
    type: 'CHOOSE_ONE', playerId, options, sistersSpell: { free, left, indexes: choices.map(choice => choice.index) },
    optional: !free, text: 'Выберите заклинание Сестёр',
  }] } };
}

export function sistersSpellEffects(index: number): readonly CardEffect[] {
  const effects: ReadonlyArray<readonly Omit<CardEffect, 'id' | 'timing'>[]> = [
    [{ type: EffectType.DRAW_CARD, value: 1 }],
    [{ type: EffectType.MOVE, target: EffectTarget.ANY_FIGHTER, value: 3, optional: true }],
    [],
    [{ type: EffectType.GAIN_ACTION, value: 1 }],
  ];
  return (effects[index] ?? []).map((effect, i) => ({
    ...effect, id: `sisters-spell-effect:${index}:${i}`, timing: EffectTiming.AFTER_COMBAT,
  }));
}

export function queueSistersSpellTarget(state: GameState, playerId: string, spell: number): GameState {
  if (spell !== 0 && spell !== 2) return state;
  const allies = state.fighters.filter(fighter => fighter.ownerId === playerId && isLivingFighter(fighter));
  const zones = new Set(allies.flatMap(fighter => getCellZones(state.boardState.cells[fighter.position.y]?.[fighter.position.x])));
  const targets = spell === 0 ? allies : state.fighters.filter(fighter => isLivingFighter(fighter) &&
    getCellZones(state.boardState.cells[fighter.position.y]?.[fighter.position.x]).some(zone => zones.has(zone)));
  if (!targets.length) return state;
  return { ...state, metadata: { ...state.metadata, pendingEffects: [...(state.metadata.pendingEffects ?? []), {
    id: `sisters-spell-target:${state.sequenceNumber}:${spell}`, type: 'TARGET_FIGHTER', playerId,
    targetFighterIds: targets.map(fighter => fighter.id), ...(spell === 0 ? { heal: 1 } : { damage: 1 }),
    text: SPELLS[spell].label,
  }] } };
}
