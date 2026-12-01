import type { FighterEffect, FighterState, GameCard, GameState, HandZoneState, Position } from '../../types/graphql';
import type { PlayerKey, PlayerSlot, PlayerSlotsState } from './types';

export function getErrorMessage(error: unknown): string {
  if (error instanceof Error) return error.message;
  if (typeof error === 'object' && error !== null && 'message' in error) {
    const msg = (error as { message?: unknown }).message;
    if (typeof msg === 'string') return msg;
  }
  return String(error);
}

export function isLoggedError(error: unknown): boolean {
  return typeof error === 'object' && error !== null && 'logged' in error && Boolean((error as { logged?: unknown }).logged);
}

export function posStr(pos: Position | string | null | undefined): string {
  if (!pos) return '(?)';
  const parsed = typeof pos === 'string' ? (JSON.parse(pos) as Position) : pos;
  return `(${parsed.x},${parsed.y})`;
}

export function cardLabel(card: GameCard | null | undefined, idx?: number): string {
  if (!card || typeof card !== 'object') return String(card);
  const vals = [
    card.attackValue != null ? `⚔${card.attackValue}` : null,
    card.defenseValue != null ? `🛡${card.defenseValue}` : null,
    card.boostValue != null ? `⬆${card.boostValue}` : null,
  ]
    .filter(Boolean)
    .join(' ');
  const prefix = idx != null ? `c${idx} ` : '';
  return `${prefix}[${card.cardType || card.type || '?'}] ${card.name || card.id} ${vals}`.trim();
}

export function extractHandCards(zone: HandZoneState | undefined): GameCard[] | null {
  if (!zone) return null;
  const raw = typeof zone.cards === 'string' ? (JSON.parse(zone.cards) as unknown) : zone.cards;
  return Array.isArray(raw) ? (raw as GameCard[]) : null;
}

export function slotByUserId(slots: PlayerSlotsState, userId: string): PlayerSlot | null {
  if (slots.P1?.userId === userId) return slots.P1;
  if (slots.P2?.userId === userId) return slots.P2;
  return null;
}

export function nameByUserId(slots: PlayerSlotsState, userId: string): string {
  const slot = slotByUserId(slots, userId);
  return slot ? `${slot.key}:${slot.username}` : userId.slice(0, 8);
}

function formatFighterEffect(fx: FighterEffect | string): string {
  return typeof fx === 'string' ? fx : fx.type;
}

export function summarizeState(
  state: GameState | null,
  slots: PlayerSlotsState,
  hands: Record<PlayerKey, GameCard[]>,
): string {
  if (!state) return '(нет состояния)';
  const lines: string[] = [];
  lines.push(
    `─── Ход ${state.turnCount} | фаза ${state.phase} | ходит ${nameByUserId(slots, state.currentTurnPlayerId)} | действий: ${state.metadata?.actionsRemaining ?? 2} | seq ${state.sequenceNumber}`,
  );
  for (const pl of state.players || []) {
    const slot = slotByUserId(slots, pl.userId);
    const hand = slot ? hands[slot.key] : [];
    lines.push(
      `${nameByUserId(slots, pl.userId)} HP ${pl.health}/${pl.maxHealth}${pl.isAlive ? '' : ' ☠ ВЫБЫЛ'} | рука: ${hand.length} карт`,
    );
  }
  const fighters = state.fighters || [];
  if (fighters.length === 0) {
    lines.push('  (бойцов на доске нет)');
  }
  fighters.forEach((f, i) => {
    const fxLabel = f.effects?.length ? ` fx:${f.effects.map(formatFighterEffect).join(',')}` : '';
    lines.push(
      `  f${i} ${f.name} (${f.type}) ${f.attackType === 'ranged' ? '🏹' : '🗡'} HP ${f.health}/${f.maxHealth} @ ${posStr(f.position)} — ${nameByUserId(slots, f.ownerId)}${fxLabel}`,
    );
  });
  const combat = state.metadata?.combatInfo;
  if (combat) {
    lines.push(
      `  ⚔ БОЙ: ${combat.attackerId} → ${combat.defenderId}, атака ${combat.attackValue ?? '?'}${combat.defenseValue != null ? `, защита ${combat.defenseValue}` : ', защита не сыграна'}`,
    );
  }
  const maneuver = state.metadata?.pendingManeuver;
  if (maneuver) lines.push(`  ⏳ Манёвр ${maneuver.id}: карта уже добрана. hand → maneuver done <c|-> [пути]`);
  const discard = state.metadata?.pendingHandDiscard;
  if (discard) lines.push(`  ⏳ Сброс ${discard.id}: выберите ${discard.count} карт командой discard <c> [...]`);
  return lines.join('\n');
}

export function diffState(
  prev: GameState | null,
  next: GameState | null,
  slots: PlayerSlotsState,
): string[] {
  if (!prev || !next) return [];
  const out: string[] = [];
  if (prev.phase !== next.phase) out.push(`фаза ${prev.phase} → ${next.phase}`);
  if (prev.turnCount !== next.turnCount) out.push(`ход ${prev.turnCount} → ${next.turnCount}`);
  if (prev.metadata?.actionsRemaining !== next.metadata?.actionsRemaining) {
    out.push(`действия ${prev.metadata?.actionsRemaining ?? 2} → ${next.metadata?.actionsRemaining ?? 2}`);
  }
  if (prev.currentTurnPlayerId !== next.currentTurnPlayerId) {
    out.push(`ходит → ${nameByUserId(slots, next.currentTurnPlayerId)}`);
  }
  const prevFighters: Record<string, FighterState> = {};
  (prev.fighters || []).forEach((f) => {
    prevFighters[f.id] = f;
  });
  (next.fighters || []).forEach((f) => {
    const old = prevFighters[f.id];
    if (!old) {
      out.push(`+ боец ${f.name} @ ${posStr(f.position)}`);
      return;
    }
    if (old.health !== f.health) out.push(`💥 ${f.name} HP ${old.health} → ${f.health}`);
    if (posStr(old.position) !== posStr(f.position)) {
      out.push(`📍 ${f.name} ${posStr(old.position)} → ${posStr(f.position)}`);
    }
  });
  (prev.players || []).forEach((pl) => {
    const cur = (next.players || []).find((x) => x.userId === pl.userId);
    if (cur && cur.health !== pl.health) {
      out.push(`❤ ${nameByUserId(slots, pl.userId)} HP ${pl.health} → ${cur.health}`);
    }
  });
  return out;
}

export function resolveFighterRef(fighters: FighterState[], ref: string): FighterState {
  const m = ref.match(/^f(\d+)$/i);
  if (m) {
    const f = fighters[Number(m[1])];
    if (!f) throw new Error(`Нет бойца ${ref} (всего ${fighters.length})`);
    return f;
  }
  const found = fighters.find(
    (f) => f.id === ref || f.id?.startsWith(ref) || f.name?.toLowerCase() === ref.toLowerCase(),
  );
  if (!found) throw new Error(`Боец «${ref}» не найден. Сделай "state" и используй f0/f1/...`);
  return found;
}

export function resolveCardRef(hand: GameCard[], slotKey: PlayerKey, ref: string): GameCard {
  const m = ref.match(/^c(\d+)$/i);
  if (m) {
    const c = hand[Number(m[1])];
    if (!c) throw new Error(`Нет карты ${ref} в руке ${slotKey} (карт: ${hand.length})`);
    return c;
  }
  const found = hand.find((c) => c.id === ref || c.id?.startsWith(ref));
  if (!found) throw new Error(`Карта «${ref}» не найдена в руке ${slotKey}. Сделай "hand"`);
  return found;
}
