import {
  CREATE_GAME,
  JOIN_GAME,
  LOGIN,
  REGISTER,
  SELECT_HERO,
  START_GAME,
  TOGGLE_READY,
  gqlRequest,
  type CreateGamePayload,
  type JoinGamePayload,
  type LoginPayload,
  type RegisterPayload,
  type SelectHeroPayload,
  type StartGamePayload,
  type ToggleReadyPayload,
} from './api';
import { getErrorMessage } from './stateFormat';
import type { GameRef, HeroOptionItem, LogEntry, PlayerSlot } from './types';

export async function loginOrRegisterP2(
  credentials: { email: string; username: string; password: string },
  push: (src: LogEntry['src'], kind: LogEntry['kind'], text: string) => void,
  sys: (text: string) => void,
): Promise<PlayerSlot> {
  try {
    const data = await gqlRequest<LoginPayload>(LOGIN, {
      email: credentials.email,
      password: credentials.password,
    });
    const slot: PlayerSlot = {
      key: 'P2',
      token: data.login.accessToken,
      userId: data.login.user.id,
      username: data.login.user.username,
    };
    push('P2', 'ok', `✔ Логин: ${slot.username} (${credentials.email})`);
    return slot;
  } catch (error: unknown) {
    sys(`Логин P2 не удался (${getErrorMessage(error)}), пробую регистрацию...`);
    const data = await gqlRequest<RegisterPayload>(REGISTER, {
      email: credentials.email,
      username: credentials.username,
      password: credentials.password,
    });
    const slot: PlayerSlot = {
      key: 'P2',
      token: data.register.accessToken,
      userId: data.register.user.id,
      username: data.register.user.username,
    };
    push('P2', 'ok', `✔ Зарегистрирован и залогинен: ${slot.username}`);
    return slot;
  }
}

export async function runFullMatchSetup(opts: {
  p1: PlayerSlot;
  p2: PlayerSlot;
  heroP1?: string;
  heroP2?: string;
  boardId?: string;
  heroes: HeroOptionItem[];
  setGameRef: (g: GameRef | null) => void;
  refreshState: () => Promise<void>;
  push: (src: LogEntry['src'], kind: LogEntry['kind'], text: string) => void;
  sys: (text: string) => void;
  step: <T>(src: LogEntry['src'], title: string, fn: () => Promise<T>) => Promise<T>;
}): Promise<void> {
  const { p1, p2, heroP1, heroP2, boardId, heroes, setGameRef, refreshState, push, sys, step } = opts;

  const created = await step('P1', `createGame(ONE_V_ONE, board=${boardId || 'default'})`, () =>
    gqlRequest<CreateGamePayload>(CREATE_GAME, { mode: 'ONE_V_ONE', boardId }, p1.token),
  );
  const g = created.createGame;
  setGameRef({ id: g.id, code: g.code, status: g.status });
  push('P1', 'ok', `✔ Игра создана: id=${g.id} code=${g.code} status=${g.status}`);

  const joined = await step('P2', 'joinGame', () =>
    gqlRequest<JoinGamePayload>(JOIN_GAME, { gameId: g.id }, p2.token),
  );
  push('P2', 'ok', `✔ Подключился (status=${joined.joinGame.status})`);

  const h1 = heroes.find((h) => h.id === heroP1);
  const h2 = heroes.find((h) => h.id === heroP2);
  await step('P1', `selectHero(${h1?.name})`, () =>
    gqlRequest<SelectHeroPayload>(SELECT_HERO, { gameId: g.id, heroId: heroP1 }, p1.token),
  );
  push('P1', 'ok', `✔ Герой: ${h1?.name}`);
  await step('P2', `selectHero(${h2?.name})`, () =>
    gqlRequest<SelectHeroPayload>(SELECT_HERO, { gameId: g.id, heroId: heroP2 }, p2.token),
  );
  push('P2', 'ok', `✔ Герой: ${h2?.name}`);

  await step('P1', 'toggleReady', () =>
    gqlRequest<ToggleReadyPayload>(TOGGLE_READY, { gameId: g.id }, p1.token),
  );
  push('P1', 'ok', '✔ Готов');
  await step('P2', 'toggleReady', () =>
    gqlRequest<ToggleReadyPayload>(TOGGLE_READY, { gameId: g.id }, p2.token),
  );
  push('P2', 'ok', '✔ Готов');

  const started = await step('P1', 'startGame', () =>
    gqlRequest<StartGamePayload>(START_GAME, { gameId: g.id }, p1.token),
  );
  const sg = started.startGame;
  setGameRef({ id: g.id, code: g.code, status: sg.status });
  push('P1', 'ok', `✔ Игра запущена: status=${sg.status} phase=${sg.phase ?? '—'}`);

  sys('Запрашиваю начальное состояние...');
  await refreshState();
  sys('Сетап завершён. Команды: help. Действия — от имени игрока, чей ход (auto).');
}
