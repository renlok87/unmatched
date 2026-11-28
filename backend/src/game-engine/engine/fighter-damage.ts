import { FighterType, type Fighter } from '../models/fighter.model';
import type { GameState } from '../models/game-state.model';
import { yennengaDamagePending, type ArcherDamage } from './yennenga';

export function isBeowulf(fighter: Fighter): boolean {
  return fighter.type === FighterType.HERO && (fighter.heroSlug ?? fighter.heroId) === 'beowulf';
}

export function beowulfRage(fighter: Fighter): number {
  return fighter.effects.find((effect) => effect.type === 'rage')?.value ?? 1;
}

export function adjustBeowulfRage(fighter: Fighter, delta: number): Fighter {
  const value = Math.max(0, Math.min(3, beowulfRage(fighter) + delta));
  return {
    ...fighter,
    effects: [
      ...fighter.effects.filter((effect) => effect.type !== 'rage'),
      { type: 'rage', duration: 'permanent', value, source: 'beowulf' },
    ],
  };
}

export function playerBeowulf(state: GameState, playerId: string): Fighter | undefined {
  return state.fighters.find(
    (fighter) =>
      fighter.ownerId === playerId &&
      isBeowulf(fighter) &&
      fighter.health > 0 &&
      !fighter.isDefeated,
  );
}

export function changeRage(state: GameState, playerId: string, delta: number): GameState {
  const beowulf = playerBeowulf(state, playerId);
  if (!beowulf) return state;
  return {
    ...state,
    fighters: state.fighters.map((fighter) =>
      fighter.id === beowulf.id ? adjustBeowulfRage(fighter, delta) : fighter,
    ),
  };
}

/** Apply one damage packet. The caller normalizes defeated players at its action boundary. */
export function damageFighter(fighter: Fighter, amount: number): Fighter {
  if (amount <= 0 || fighter.health <= 0 || fighter.isDefeated) return fighter;
  const damaged = { ...fighter, health: Math.max(0, fighter.health - amount) };
  return isBeowulf(damaged) ? adjustBeowulfRage(damaged, 1) : damaged;
}

export function applyDamagePacket(state: GameState, fighterId: string, amount: number, archers: ArcherDamage = {}): GameState {
  const redirected = Object.values(archers).reduce((sum, damage) => sum + damage, 0);
  return { ...state, fighters: state.fighters.map(fighter => damageFighter(fighter,
    fighter.id === fighterId ? amount - redirected : (archers[fighter.id] ?? 0))) };
}

export function damageOrOfferArchers(state: GameState, fighterId: string, amount: number): GameState {
  const pending = yennengaDamagePending(state, { fighterId, amount, combat: false });
  if (!pending) return applyDamagePacket(state, fighterId, amount);
  return { ...state, metadata: { ...state.metadata, pendingEffects: [...(state.metadata.pendingEffects ?? []), pending] } };
}
