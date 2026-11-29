import type { Fighter, FighterEffect } from '../models/fighter.model';

export type ExpansionCounter = 'doubloons' | 'teslaCoils';

const initial = { doubloons: 2, teslaCoils: 1 } as const;

export function expansionCounter(fighter: Fighter, counter: ExpansionCounter): number {
  return fighter.effects.find(effect => effect.type === counter)?.value ?? initial[counter];
}

export function startingExpansionCounters(slug: string): FighterEffect[] {
  const type = slug === 'blackbeard' ? 'doubloons' : slug === 'nikola-tesla' ? 'teslaCoils' : undefined;
  return type ? [{ type, value: initial[type], duration: 'permanent' }] : [];
}

export function adjustExpansionCounter(fighter: Fighter, counter: ExpansionCounter, delta: number): Fighter {
  const max = counter === 'doubloons' ? 3 : 2;
  const value = Math.min(max, Math.max(0, expansionCounter(fighter, counter) + delta));
  return {
    ...fighter,
    effects: [...fighter.effects.filter(effect => effect.type !== counter), { type: counter, value, duration: 'permanent' }],
  };
}
