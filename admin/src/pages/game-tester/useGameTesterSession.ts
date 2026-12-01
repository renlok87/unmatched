import { useEffect, useRef, useState } from 'react';
import { message } from 'antd';
import type { GameCard, GameState } from '../../types/graphql';
import {
  BOARD_OPTIONS,
  GAME_STATE,
  GqlError,
  HERO_OPTIONS,
  decodeJwtUserId,
  gqlRequest,
  type BoardOptionsPayload,
  type GameStatePayload,
  type HeroOptionsPayload,
} from './api';
import { executeTesterCommand, runTypedGameAction } from './commandRunner';
import { loginOrRegisterP2, runFullMatchSetup } from './gameSetup';
import {
  diffState,
  extractHandCards,
  getErrorMessage,
  isLoggedError,
  slotByUserId,
  summarizeState,
} from './stateFormat';
import {
  DEFAULT_BOARD_ID,
  HELP_TEXT,
  type ActorMode,
  type BoardOptionItem,
  type GameRef,
  type HeroOptionItem,
  type LogEntry,
  type PlayerKey,
  type PlayerSlot,
  type PlayerSlotsState,
} from './types';

let logId = 0;

export function useGameTesterSession() {
  const [log, setLog] = useState<LogEntry[]>([]);
  const [busy, setBusy] = useState(false);

  const [p2Email, setP2Email] = useState('tester2@unmached.local');
  const [p2Username, setP2Username] = useState('tester2');
  const [p2Password, setP2Password] = useState('Tester123!');

  const [heroes, setHeroes] = useState<HeroOptionItem[]>([]);
  const [boards, setBoards] = useState<BoardOptionItem[]>([]);
  const [heroP1, setHeroP1] = useState<string>();
  const [heroP2, setHeroP2] = useState<string>();
  const [boardId, setBoardId] = useState<string>();

  const [p1, setP1] = useState<PlayerSlot | null>(null);
  const [p2, setP2] = useState<PlayerSlot | null>(null);
  const [game, setGame] = useState<GameRef | null>(null);
  const [actor, setActor] = useState<ActorMode>('auto');
  const [cmd, setCmd] = useState('');

  const stateRef = useRef<GameState | null>(null);
  const handsRef = useRef<Record<PlayerKey, GameCard[]>>({ P1: [], P2: [] });
  const gameIdRef = useRef<string | null>(null);
  const slotsRef = useRef<PlayerSlotsState>({ P1: null, P2: null });

  const setGameRef = (g: GameRef | null) => {
    setGame(g);
    gameIdRef.current = g?.id ?? null;
  };

  const push = (src: LogEntry['src'], kind: LogEntry['kind'], text: string) => {
    setLog((prev) => [...prev, { id: ++logId, ts: new Date().toLocaleTimeString(), src, kind, text }]);
  };

  const sys = (text: string) => push('SYS', 'info', text);
  const err = (src: LogEntry['src'], text: string) => push(src, 'error', `✖ ${text}`);
  const adminToken = () => localStorage.getItem('accessToken') || '';

  const ensureP1 = (): PlayerSlot => {
    if (slotsRef.current.P1) return slotsRef.current.P1;
    const token = adminToken();
    const slot: PlayerSlot = { key: 'P1', token, userId: decodeJwtUserId(token) || '', username: 'admin' };
    slotsRef.current.P1 = slot;
    setP1(slot);
    return slot;
  };

  const ensureP2 = async (): Promise<PlayerSlot> => {
    if (slotsRef.current.P2) return slotsRef.current.P2;
    const slot = await loginOrRegisterP2({ email: p2Email, username: p2Username, password: p2Password }, push, sys);
    slotsRef.current.P2 = slot;
    setP2(slot);
    return slot;
  };

  const resolveActor = (action: string): PlayerSlot => {
    if (actor === 'P1') return ensureP1();
    if (actor === 'P2') {
      if (!slotsRef.current.P2) throw new Error('P2 не залогинен — нажми «Сетап игры» или «Логин P2»');
      return slotsRef.current.P2;
    }
    const state = stateRef.current;
    if (!state) return ensureP1();
    if (action === 'defense') {
      const defenderId = state.metadata?.combatInfo?.defenderId;
      const slot = defenderId ? slotByUserId(slotsRef.current, defenderId) : null;
      if (slot) return slot;
      const other = state.currentTurnPlayerId === slotsRef.current.P1?.userId ? slotsRef.current.P2 : slotsRef.current.P1;
      return other ?? ensureP1();
    }
    return slotByUserId(slotsRef.current, state.currentTurnPlayerId) ?? ensureP1();
  };

  const acceptState = (rawState: string | null, viewer: PlayerKey) => {
    if (!rawState) return;
    let parsed: GameState;
    try {
      parsed = (typeof rawState === 'string' ? JSON.parse(rawState) : rawState) as GameState;
    } catch {
      push('SYS', 'block', String(rawState).slice(0, 2000));
      return;
    }
    const changes = diffState(stateRef.current, parsed, slotsRef.current);
    stateRef.current = parsed;
    const slot = slotsRef.current[viewer];
    if (slot) {
      const cards = extractHandCards(parsed.handZones?.[slot.userId]);
      if (cards) handsRef.current[viewer] = cards;
    }
    changes.forEach((c) => push('SYS', 'info', `  Δ ${c}`));
    push('SYS', 'block', summarizeState(parsed, slotsRef.current, handsRef.current));
  };

  const refreshState = async (silent = false, slotsOverride?: PlayerSlot[]) => {
    const gameId = gameIdRef.current;
    if (!gameId) throw new Error('Нет активной игры');
    const slots = slotsOverride ?? ([slotsRef.current.P1, slotsRef.current.P2].filter(Boolean) as PlayerSlot[]);
    let last: GameState | null = null;
    for (const slot of slots) {
      const data = await gqlRequest<GameStatePayload>(GAME_STATE, { gameId }, slot.token);
      if (!data.gameState) continue;
      const parsed = JSON.parse(data.gameState.state) as GameState;
      const cards = extractHandCards(parsed.handZones?.[slot.userId]);
      if (cards) handsRef.current[slot.key] = cards;
      last = parsed;
    }
    if (last) {
      stateRef.current = last;
      if (!silent) push('SYS', 'block', summarizeState(last, slotsRef.current, handsRef.current));
    } else if (!silent) {
      sys('gameState вернул null — состояние игры ещё не создано');
    }
  };

  const step = async <T,>(src: LogEntry['src'], title: string, fn: () => Promise<T>): Promise<T> => {
    push(src, 'action', `▶ ${title}`);
    try {
      return await fn();
    } catch (error: unknown) {
      err(src, getErrorMessage(error));
      throw error;
    }
  };

  useEffect(() => {
    ensureP1();
    const token = adminToken();
    Promise.all([
      gqlRequest<HeroOptionsPayload>(HERO_OPTIONS, {}, token),
      gqlRequest<BoardOptionsPayload>(BOARD_OPTIONS, {}, token),
    ])
      .then(([h, b]) => {
        setHeroes(h.heroList.items);
        setBoards(b.boardList.items);
        if (h.heroList.items[0]) setHeroP1((prev) => prev ?? h.heroList.items[0]?.id);
        if (h.heroList.items[1]) setHeroP2((prev) => prev ?? h.heroList.items[1]?.id);
        const preferred = b.boardList.items.find((x) => x.id === DEFAULT_BOARD_ID) ?? b.boardList.items[0];
        if (preferred) setBoardId((prev) => prev ?? preferred.id);
      })
      .catch((error: unknown) => err('SYS', `Справочники не загрузились: ${getErrorMessage(error)}`));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const loginP2 = () => {
    setBusy(true);
    ensureP2()
      .catch((error: unknown) => err('P2', getErrorMessage(error)))
      .finally(() => setBusy(false));
  };

  const setupGame = async () => {
    setBusy(true);
    try {
      const p1Slot = ensureP1();
      sys('=== ПОЛНЫЙ СЕТАП ИГРЫ 1v1 ===');
      const p2Slot = await ensureP2();
      await runFullMatchSetup({
        p1: p1Slot,
        p2: p2Slot,
        heroP1,
        heroP2,
        boardId,
        heroes,
        setGameRef,
        refreshState,
        push,
        sys,
        step,
      });
    } catch (error: unknown) {
      err('SYS', getErrorMessage(error));
      sys('Сетап прерван.');
    } finally {
      setBusy(false);
    }
  };

  const execCommand = async (raw: string) => {
    const parts = raw.trim().split(/\s+/);
    const command = parts[0]?.toLowerCase();
    if (!command) return;
    push('SYS', 'info', `> ${raw.trim()}`);
    if (command === 'help') {
      push('SYS', 'block', HELP_TEXT);
      return;
    }
    if (!game || !gameIdRef.current) {
      err('SYS', 'Нет активной игры — нажми «Сетап игры»');
      return;
    }
    setBusy(true);
    try {
      await executeTesterCommand(parts, {
        gameId: gameIdRef.current,
        getState: () => stateRef.current,
        getHands: () => handsRef.current,
        ensureP1,
        resolveActor,
        refreshState,
        push,
        sys,
        err,
        step,
        runAction: (slot, title, mutation, variables, resultKey) =>
          runTypedGameAction(slot, title, mutation, variables, resultKey, { step, push, acceptState }),
        clearGame: () => {
          setGameRef(null);
          stateRef.current = null;
        },
      });
    } catch (error: unknown) {
      if (!(error instanceof GqlError) && !isLoggedError(error)) {
        err('SYS', getErrorMessage(error));
      }
    } finally {
      setBusy(false);
    }
  };

  const onCmdSubmit = () => {
    if (!cmd.trim() || busy) return;
    const value = cmd;
    setCmd('');
    void execCommand(value);
  };

  const copyLog = async () => {
    await navigator.clipboard.writeText(log.map((e) => `[${e.ts}] [${e.src}] ${e.text}`).join('\n'));
    message.success('Лог скопирован');
  };

  return {
    log,
    busy,
    p2Email,
    p2Username,
    p2Password,
    setP2Email,
    setP2Username,
    setP2Password,
    heroes,
    boards,
    heroP1,
    heroP2,
    boardId,
    setHeroP1,
    setHeroP2,
    setBoardId,
    p1,
    p2,
    game,
    state: stateRef.current,
    actor,
    setActor,
    cmd,
    setCmd,
    loginP2,
    setupGame,
    execCommand,
    onCmdSubmit,
    showHelp: () => push('SYS', 'block', HELP_TEXT),
    copyLog,
    clearLog: () => setLog([]),
  };
}
