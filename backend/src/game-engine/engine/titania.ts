import { FighterType, type Fighter } from '../models/fighter.model';
import type { GameState } from '../models/game-state.model';
import { stateShuffle } from './rng';

const GLAMOURS = ['greed', 'invisibility', 'jealousy', 'love', 'rhyme', 'sleep'] as const;
export type Glamour = typeof GLAMOURS[number];
export interface GlamourState {
  readonly deck: readonly Glamour[];
  readonly active?: Glamour;
  readonly discard: readonly Glamour[];
}

const GLAMOUR_EFFECT = 'titania-glamour';

function isTitaniaTeam(fighter: Fighter): boolean {
  return (fighter.heroSlug ?? fighter.heroId) === 'titania';
}

function updateGlamour(state: GameState, playerId: string, glamour: GlamourState): GameState {
  return {
    ...state,
    fighters: state.fighters.map(fighter => fighter.ownerId === playerId && isTitaniaTeam(fighter) ? {
      ...fighter,
      effects: [...fighter.effects.filter(effect => effect.source !== GLAMOUR_EFFECT),
        ...(glamour.active ? [{ type: `glamour-${glamour.active}`, duration: 'permanent' as const, source: GLAMOUR_EFFECT }] : [])],
    } : fighter),
    metadata: { ...state.metadata, glamours: { ...state.metadata.glamours, [playerId]: glamour } },
  };
}

export function startTitaniaTurn(state: GameState): GameState {
  const playerId = state.currentTurnPlayerId;
  if (!state.fighters.some(fighter => fighter.ownerId === playerId && fighter.type === FighterType.HERO &&
      isTitaniaTeam(fighter) && fighter.health > 0 && !fighter.isDefeated)) return state;
  let glamour = state.metadata.glamours?.[playerId];
  if (!glamour) {
    const shuffled = stateShuffle(state, GLAMOURS);
    state = shuffled.state;
    glamour = { deck: shuffled.items, discard: [] };
  }
  if (glamour.active || !glamour.deck.length) return state;
  const [active, ...deck] = glamour.deck;
  return updateGlamour(state, playerId, { ...glamour, deck, active });
}

export function discardGlamour(state: GameState, playerId: string): GameState {
  const glamour = state.metadata.glamours?.[playerId];
  if (!glamour?.active) return state;
  return updateGlamour(state, playerId, { ...glamour, active: undefined, discard: [...glamour.discard, glamour.active] });
}

export function recoverGlamour(state: GameState, playerId: string, card: Glamour): GameState {
  const glamour = state.metadata.glamours?.[playerId];
  if (!glamour?.discard.includes(card)) return state;
  return updateGlamour(state, playerId, { ...glamour, deck: [...glamour.deck, card], discard: glamour.discard.filter(item => item !== card) });
}

export function hasGlamour(fighter: Fighter, glamour: Glamour): boolean {
  return fighter.effects.some(effect => effect.source === GLAMOUR_EFFECT && effect.type === `glamour-${glamour}`);
}
