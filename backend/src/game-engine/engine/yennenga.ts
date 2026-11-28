import { getCellZones } from '../models/board.model';
import { FighterType, type Fighter } from '../models/fighter.model';
import type { GameState, PendingEffect } from '../models/game-state.model';
import { isLivingFighter } from '../movement/traversal';

export interface YennengaDamage {
  readonly fighterId: string;
  readonly amount: number;
  readonly combat: boolean;
  readonly assigned?: ArcherDamage;
  readonly visited?: readonly string[];
}

export type ArcherDamage = Readonly<Record<string, number>>;

function eligibleArchers(state: GameState, packet: YennengaDamage): { hero?: Fighter; archers: Fighter[] } {
  const hero = state.fighters.find(f => f.id === packet.fighterId && f.type === FighterType.HERO &&
    (f.heroSlug ?? f.heroId) === 'yennenga' && isLivingFighter(f));
  if (!hero || packet.amount <= 0) return { archers: [] };
  const zones = getCellZones(state.boardState.cells[hero.position.y]?.[hero.position.x]);
  const archers = state.fighters.filter(f => hero.sidekickIds?.includes(f.id) && f.ownerId === hero.ownerId &&
    isLivingFighter(f) && getCellZones(state.boardState.cells[f.position.y]?.[f.position.x]).some(zone => zones.includes(zone)));
  return { hero, archers };
}

export function yennengaDamagePending(state: GameState, packet: YennengaDamage): PendingEffect | undefined {
  const { hero, archers } = eligibleArchers(state, packet);
  const archer = archers.find(f => !packet.visited?.includes(f.id));
  const remaining = packet.amount - Object.values(packet.assigned ?? {}).reduce((sum, hp) => sum + hp, 0);
  if (!hero || !archer || remaining <= 0) return undefined;
  const number = (hero.sidekickIds?.indexOf(archer.id) ?? 0) + 1;
  return {
    id: `yennenga-damage:${hero.id}:${state.sequenceNumber}:${state.metadata.pendingEffects?.length ?? 0}:${number}`,
    type: 'CHOOSE_ONE', playerId: hero.ownerId, yennengaDamage: packet, damageArcherId: archer.id,
    text: `Лучник ${number}: сколько урона перенаправить? Осталось ${remaining}.`,
    options: Array.from({ length: Math.min(archer.health, remaining) + 1 }, (_, index) => ({
      index, label: index === 0 ? 'Не перенаправлять' : `Перенаправить ${index}`,
    })),
  };
}

export function validArcherDamage(state: GameState, packet: YennengaDamage, desired: ArcherDamage): boolean {
  if (!Object.keys(desired).length) return true;
  const { archers } = eligibleArchers(state, packet);
  return Object.values(desired).reduce((sum, hp) => sum + hp, 0) <= packet.amount &&
    Object.entries(desired).every(([id, amount]) => Number.isInteger(amount) && amount > 0 &&
      archers.some(archer => archer.id === id && archer.health >= amount));
}
