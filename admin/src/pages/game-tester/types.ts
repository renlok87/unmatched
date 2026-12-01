import type { BoardListItemDto, HeroListItemDto } from '../../types/graphql';

/** Доска по умолчанию — Marmoreal · original map (НД-1, backend/src/games/default-board.ts) */
export const DEFAULT_BOARD_ID = 'c121b47f8d6eb28daccb76d05';

export type PlayerKey = 'P1' | 'P2';

export type ActorMode = 'auto' | PlayerKey;

export interface PlayerSlot {
  key: PlayerKey;
  token: string;
  userId: string;
  username: string;
}

export interface PlayerSlotsState {
  P1: PlayerSlot | null;
  P2: PlayerSlot | null;
}

export interface LogEntry {
  id: number;
  ts: string;
  src: PlayerKey | 'SYS';
  kind: 'info' | 'ok' | 'error' | 'action' | 'block';
  text: string;
}

export interface GameRef {
  id: string;
  code: string | null;
  status: string;
}

export type HeroOptionItem = Pick<HeroListItemDto, 'id' | 'name' | 'health' | 'fighterType'>;
export type BoardOptionItem = Pick<BoardListItemDto, 'id' | 'name' | 'width' | 'height'>;

export const LOG_COLORS: Record<string, string> = {
  SYS: '#9e9e9e',
  P1: '#4fc3f7',
  P2: '#ffb74d',
};

export const KIND_COLORS: Record<string, string> = {
  error: '#ef5350',
  ok: '#81c784',
};

export const HELP_TEXT = `Команды (2 действия за ход; после 2-го — авто-завершение хода):
  state            — краткое состояние игры
  state raw        — полный JSON состояния
  hand [p1|p2]     — рука игрока (карты с индексами c0, c1, ...)
  maneuver         — начать манёвр: потратить действие, добрать карту; затем посмотри hand
  maneuver done <c|-> [f0 x,y x,y ; f1 x,y] — выбрать BOOST и завершить начатый манёвр
  maneuver done -  — завершить без движения и без BOOST
  discard <c> [...] — выбрать ровно лишние экземпляры при сбросе в конце хода
  attack <f1> <f2> <c> [<ab>]  — атака (+ability-BOOST Arthur, коммит при объявлении)
  scheme <c>       — разыграть scheme-карту (тратит 1 действие)
  pending          — список отложенных эффектов (выбор игрока)
  peffect <id> <f> <x>,<y> — резолв отложенного MOVE/PLACE; peffect <id> <f> — TARGET_FIGHTER; peffect <id> <x>,<y> — CHOOSE_SPACE (клетка без бойца); peffect <id> card <c0> [<c1> ...] — DISCARD_CARDS (сколько требует value) / BOOST_CHOICE — ровно одна (карта-буст боя ПОСЛЕ reveal) / DECK_TOP_PICK (PICK — value карт, ORDER — полный порядок)
  pdecline <id>     — отклонить опциональный отложенный эффект
  defense <c>      — карта защиты (BOOST-эффект карты защиты, как у атаки, выбирается после reveal)
  resolve          — разрешить бой
  end              — завершить ход, только если действий и ожидающих выборов не осталось
  door <x> <y>     — открыть/закрыть дверь
  abort            — прервать игру
  help             — эта справка
Актор: auto — мутация уходит от имени игрока, чей сейчас ход
(defense — от имени защищающегося). Можно зафиксировать P1/P2.`;
