/** GD-039 Sol6: полный матч VS_AI на ЖИВОЙ изолированной S10-инфраструктуре.
 *  Настоящий Postgres (S10_TEST_DB_URL, порт 55435) + настоящий Redis
 *  (S10_TEST_REDIS_PORT, по умолчанию 6382), ПРОДАКШН-колоды King Arthur /
 *  Medusa (по 30 карт из сидов, развёрнутые по count), ЕДИНЫЙ bot-identity
 *  на оба матча. Оба сидa играют детерминированной greedy-политикой через
 *  РЕАЛЬНЫЕ executor/saveState/loadState/lock/pubsub — без моков игровой
 *  логики. Харнесс не дропает и не сбрасывает ничего: создаются и удаляются
 *  только собственные строки (users → game каскадом GamePlayer/GameState/
 *  GameAction/UserStats).
 *
 *  Известный зазор слайса: BullMQ-воркер combat-timeout в live-прогон не
 *  поднимается (упрощение харнесса): дедлайны боя бот планирует только в
 *  юнит-прогоне (ai-turn/s07 specs). Здесь бот-атака не ждёт 30с окно
 *  защиты — человек-политика отвечает немедленно. */
import { PrismaClient } from '@prisma/client';
import { randomUUID } from 'node:crypto';
import { GameStateService } from './game-state.service';
import { GameSubscriptionService } from './game-subscription.service';
import { RedisService } from '../redis/redis.service';
import { DistributedLockService } from '../common/services/distributed-lock.service';
import { GameInitializationService } from './services/game-initialization.service';
import { AiTurnService, dispatchAiAction } from './services/ai-turn.service';
import { AiDecisionService } from '../game-engine/services/ai-decision.service';
import { GameActionExecutorService } from '../game-engine/services/game-action-executor.service';
import { CardEffectExecutorService } from '../game-engine/effects/card-effect-executor.service';
import { DeckManagementService } from '../game-engine/services/deck-management.service';
import { GameRulesValidator } from '../game-engine/validators/game-rules.validator';
import { CombatResolverService } from '../game-engine/engine/combat-resolver.service';
import { AdjacencyService } from '../game-engine/engine/adjacency.service';
import { ValueModifierService } from '../game-engine/engine/value-modifier.service';
import { HeroAbilityRegistry } from '../game-engine/abilities/hero-ability-registry';
import { GamePhase, CardType, FighterType, createEmptyBoardState } from '../game-engine/models';
import { GraphQLError } from 'graphql';
import { GameActionsResolver } from './resolvers/game-actions.resolver';
import { CombatResolveGuard } from './guards/game-turn.guard';
import * as fs from 'node:fs';
import * as path from 'node:path';
import { HERO_RU } from '../../prisma/fix-roster-ru';
import { specialRosterEffects } from '../game-engine/effects/special-roster-effects';
import { journalActionType } from './models/game-action.model';
import { loadReplay, replayGame } from './replay/replay';
import { DEFAULT_BOARD_ID } from './default-board';
import type { GameState } from './game-state.service';

const dbUrl = process.env.S10_TEST_DB_URL;
const redisPort = Number(process.env.S10_TEST_REDIS_PORT ?? 6382);
const describeLive = dbUrl ? describe : describe.skip;

/** Максимальный seq — страховка от бесконечного матча; реальный матч
 *  Arthur/Medusa на greedy закрывается далеко раньше (exhaustion + урон). */
const SEQ_HARD_CAP = 2000;

function buildStack(prisma: unknown, redis: RedisService) {
  const metrics = {
    measureServiceDuration: async (_a: string, _b: string, run: () => unknown) => run(),
    measureValidation: async (_a: string, run: () => unknown) => run(),
    incrementGameAction: () => {},
    incrementError: () => {},
  } as any;
  const adjacency = new AdjacencyService();
  const values = new ValueModifierService();
  const decks = new DeckManagementService();
  const registry = new HeroAbilityRegistry();
  const executor = new GameActionExecutorService(
    new GameRulesValidator(adjacency),
    new CombatResolverService(registry, metrics),
    undefined as any,
    values,
    adjacency,
    metrics,
    decks,
    new CardEffectExecutorService(values, metrics, adjacency, decks),
    registry,
  );
  const subscription = new GameSubscriptionService(redis);
  const stateService = new GameStateService(prisma as any, redis, subscription as any);
  const lock = new DistributedLockService(redis);
  // Журнал команд пишет saveState в своей транзакции (DET-2) — отдельного
  // сервиса журнала харнессу не нужно.
  const decision = new AiDecisionService(adjacency);
  const aiTurn = new AiTurnService(
    prisma as any,
    lock,
    stateService,
    subscription as any,
    executor,
    decision,
  );
  return { executor, subscription, stateService, lock, decision, aiTurn };
}

describeLive('S10 GD-039: полный матч VS_AI на живых Postgres+Redis', () => {
  let prisma: PrismaClient;
  let redis: RedisService;
  let stack: ReturnType<typeof buildStack>;
  let botId: string;
  let humanId: string;
  let boardId: string;
  const gameIds: string[] = [];

  beforeAll(async () => {
    prisma = new PrismaClient({ datasources: { db: { url: dbUrl! } } });
    redis = new RedisService({
      get: (key: string) =>
        key === 'REDIS_HOST' ? '127.0.0.1' : key === 'REDIS_PORT' ? String(redisPort) : undefined,
    } as any);
    await redis.onModuleInit();
    await (redis as any).client.ping();
    stack = buildStack(prisma, redis);
    await stack.subscription.onModuleInit();

    // единый bot-identity + один human-identity на весь прогон
    const suffix = randomUUID().slice(0, 8);
    botId = `s10-bot-${suffix}`;
    humanId = `s10-human-${suffix}`;
    await prisma.user.createMany({
      data: [
        { id: botId, email: `${botId}@test.invalid`, username: botId, password: 'test' },
        { id: humanId, email: `${humanId}@test.invalid`, username: humanId, password: 'test' },
      ],
    });
    // Только реальные карты (решение 2026-10-04): матч идёт на Marmoreal · original map
    const board = await prisma.board.findUnique({ where: { id: DEFAULT_BOARD_ID } });
    if (!board) throw new Error('S10 test DB: нет Marmoreal · original map — сиды карт не прогнаны');
    boardId = board.id;
  }, 60_000);

  afterAll(async () => {
    try {
      await prisma.game.deleteMany({ where: { id: { in: gameIds } } });
      await prisma.user.deleteMany({ where: { id: { in: [botId, humanId] } } });
    } finally {
      await stack?.subscription.onModuleDestroy();
      await redis?.onModuleDestroy();
      await prisma?.$disconnect();
    }
  }, 60_000);

  const createVsAiGame = async (
    humanHeroName: string,
    botHeroName: string,
    botSeat: 0 | 1 = 1,
  ): Promise<string> => {
    const [humanHero, botHero] = await Promise.all([
      prisma.hero.findFirst({ where: { name: humanHeroName } }),
      prisma.hero.findFirst({ where: { name: botHeroName } }),
    ]);
    if (!humanHero || !botHero) throw new Error(`S10 test DB: нет героев ${humanHeroName}/${botHeroName}`);
    const gameId = `s10-match-${randomUUID().slice(0, 8)}`;
    gameIds.push(gameId);
    await prisma.game.create({
      data: {
        id: gameId, hostId: humanId, opponentId: botId, boardId,
        mode: 'VS_AI', status: 'IN_PROGRESS', version: 1,
      },
    });
    // первым ходит seatOrder 0 (GD-016); бот-first матч → бот на seat 0
    await prisma.gamePlayer.createMany({
      data: [
        { gameId, userId: botId, heroId: botHero.id, isReady: true, seatOrder: botSeat },
        { gameId, userId: humanId, heroId: humanHero.id, isReady: true, seatOrder: (1 - botSeat) as 0 | 1 },
      ],
    });
    const init = new GameInitializationService(prisma as any, stack.stateService);
    await init.initializeGameState(gameId);
    return gameId;
  };

  /** Матч: бот — дрейном AiTurnService (реальный prisma/lock/save), человек —
   *  той же greedy-политикой через dispatchAiAction + реальный saveState. */
  const playMatch = async (gameId: string): Promise<GameState> => {
    let lastSeq = 0;
    for (let round = 0; round < SEQ_HARD_CAP; round++) {
      let state = await stack.stateService.loadState(gameId);
      if (state.sequenceNumber <= lastSeq && round > 0) {
        throw new Error(`seq не растёт (round ${round}, seq ${state.sequenceNumber}) — зависание`);
      }
      lastSeq = state.sequenceNumber;

      await stack.aiTurn.maybeRunAiTurns(gameId);
      state = await stack.stateService.loadState(gameId);
      if (state.phase === GamePhase.GAME_OVER) return state;

      const action = stack.decision.decide(state, humanId);
      if (action) {
        const { result, eventType, command } = await dispatchAiAction(stack.executor, action, {
          userId: humanId, gameId, currentState: state, now: new Date(),
        });
        if (!result.success || !result.gameState) {
          throw new Error(`human ${action.kind} отклонён: ${result.error}`);
        }
        if (result.gameState.sequenceNumber <= state.sequenceNumber) {
          throw new Error(`human ${action.kind} без прогресса seq`);
        }
        // зеркало game-actions.resolver: команда и (терминал) GAME_ENDED —
        // в транзакции состояния
        await stack.stateService.saveState(gameId, result.gameState, {
          journal: [{
            type: journalActionType(eventType),
            playerId: humanId,
            payload: { action: `human:${action.kind}`, input: action },
            command,
          }],
        });
      }
      // action===null → ход бота/бой на стороне бота: следующий круг дрейна
    }
    throw new Error(`матч не завершился за ${SEQ_HARD_CAP} шагов`);
  };

  const assertMatchInvariants = async (gameId: string, final: GameState) => {
    // терминальное состояние реально в БД (не только в памяти)
    const row = await prisma.gameState.findUnique({ where: { gameId } });
    expect(row!.phase).toBe(GamePhase.GAME_OVER);
    expect(row!.sequenceNumber).toBe(final.sequenceNumber);
    const game = await prisma.game.findUnique({ where: { id: gameId } });
    expect(game!.status).toBe('FINISHED');
    expect(game!.winnerId).toBeDefined();
    expect([botId, humanId]).toContain(final.metadata.winnerId);
    expect(final.metadata.pendingEffects ?? []).toHaveLength(0);

    // консервация карт: 30 инстансов на сид (рука+колода+сброс), без дублей
    const seen = new Set<string>();
    for (const uid of [botId, humanId]) {
      const hand = final.handZones[uid]?.cards ?? [];
      const draw = final.decks[uid]?.drawPile ?? [];
      const discard = final.discardPiles[uid] ?? [];
      expect(hand.length + draw.length + discard.length).toBe(30);
      for (const c of [...hand, ...draw, ...discard]) {
        expect(seen.has(c.id)).toBe(false);
        seen.add(c.id);
      }
    }

    // журнал: ходы бота записаны, терминал есть, input бота приватен
    const actions = await prisma.gameAction.findMany({
      where: { gameId }, orderBy: { sequenceNumber: 'asc' },
    });
    const botActions = actions.filter((a) => a.playerId === botId);
    expect(botActions.length).toBeGreaterThan(5);
    expect(actions.some((a) => a.type === 'GAME_ENDED')).toBe(true);

    const humanView = await stack.stateService.getEventsSince(gameId, 0, humanId);
    const botView = await stack.stateService.getEventsSince(gameId, 0, botId);
    const humanBySeq = new Map(humanView.map((e) => [e.sequenceNumber, JSON.parse(e.payload)]));
    const botInputSeqs: number[] = [];
    for (const e of botView) {
      const payload = JSON.parse(e.payload);
      if (payload.input !== undefined && e.playerId === botId) botInputSeqs.push(e.sequenceNumber);
    }
    expect(botInputSeqs.length).toBeGreaterThan(0); // бот видит свой input
    for (const seq of botInputSeqs) {
      // человек на той же записи видит только action — без карт/секретов
      expect(humanBySeq.get(seq)).toBeDefined();
      expect(humanBySeq.get(seq)!.input).toBeUndefined();
      expect(humanBySeq.get(seq)!.action).toMatch(/^ai:/);
    }

    // GD-039/S10 catch-up живого матча: клиентский цикл eventsSince/hasMore
    // доставляет ВЕСЬ журнал ровно один раз (терминальная пара одного seq —
    // обе строки), терминал последним, приватность на каждой странице.
    // Число записей живого матча НЕ гарантировано >100 — это доказательство
    // end-to-end ДОСТАВКИ, а не multi-page/boundary-разреза. Доказательство
    // пагинации по границе — синтетическая 151-строчная регрессия в
    // s10-journal-pagination.spec.ts.
    // DET-2: журнал пишется в транзакции состояния — запись не может
    // закоммититься позже продвижения клиентского курсора. Для клиента журнал
    // по-прежнему НЕ replay (16-network-contract.md §3): snapshot авторитетен,
    // CUE записей с seq <= применённого клиентом не проигрывается.
    const dbCount = await prisma.gameAction.count({ where: { gameId } });
    const PAGE = 100;
    const catchUp: Awaited<ReturnType<typeof stack.stateService.getEventsSince>> = [];
    let since = 0;
    for (let hop = 0; hop < 40; hop++) {
      const page = await stack.stateService.getEventsSince(gameId, since, humanId);
      catchUp.push(...page);
      if (page.length < PAGE) break;
      since = page[page.length - 1].sequenceNumber;
    }
    expect(catchUp).toHaveLength(dbCount); // весь журнал доставлен
    expect(new Set(catchUp.map((e) => `${e.sequenceNumber}:${e.type}`)).size).toBe(dbCount); // без дублей
    expect(catchUp[catchUp.length - 1].type).toBe('GAME_ENDED'); // терминал последним
    for (const e of catchUp) {
      // приватность на каждой странице: input бота не утекает человеку,
      // команда реплея и хеш состояния не уходят никому
      if (e.playerId === botId) expect(JSON.parse(e.payload).input).toBeUndefined();
      expect(JSON.parse(e.payload).cmd).toBeUndefined();
      expect(JSON.parse(e.payload).hash).toBeUndefined();
    }

    // DET-2: живой матч на Postgres воспроизводится по стартовому снимку и
    // журналу команд с совпадением канонического хеша на каждом шаге
    const replay = await loadReplay(prisma as any, gameId);
    expect(replay).not.toBeNull();
    const replayed = await replayGame(stack.executor, replay!.start, replay!.rows);
    expect(replayed.divergence).toBeUndefined();
    expect(replayed.state.sequenceNumber).toBe(final.sequenceNumber);
  };

  it('бот=Medusa vs человек=King Arthur: полный матч до GAME_OVER на реальной персистентности', async () => {
    const gameId = await createVsAiGame('King Arthur', 'Medusa');
    const final = await playMatch(gameId);
    await assertMatchInvariants(gameId, final);
  }, 240_000);

  it('бот=King Arthur vs человек=Medusa (обратные сиды, бот — seat 0 ходит первым, тот же bot-identity): полный матч', async () => {
    const gameId = await createVsAiGame('Medusa', 'King Arthur', 0);
    // bot-first стартап: инициализация отдала первый ход сиду 0 — боту
    const start = await stack.stateService.loadState(gameId);
    expect(start.currentTurnPlayerId).toBe(botId);
    const final = await playMatch(gameId);
    await assertMatchInvariants(gameId, final);
  }, 240_000);
});

describe('S10 BUG-LIVE-02/03/04/05: VS_AI concurrent resolveCombat + RU roster localization invariants', () => {
  it('concurrent Host + AI resolveCombat and pendingEffects pause produce 0 WARN and structured ruleCodes', async () => {
    let saved: GameState = {
      gameId: 's10-race-1',
      sequenceNumber: 10,
      phase: GamePhase.COMBAT_RESOLVE,
      turnCount: 2,
      currentTurnPlayerId: 'bot',
      players: [
        { userId: 'human', heroId: 'h1', health: 12, maxHealth: 12, fighterIds: ['f-human'], isAlive: true },
        { userId: 'bot', heroId: 'h2', health: 12, maxHealth: 12, fighterIds: ['f-bot'], isAlive: true },
      ],
      fighters: [
        {
          id: 'f-human', ownerId: 'human', heroId: 'h1', name: 'Hero', type: FighterType.HERO,
          health: 12, maxHealth: 12, movement: 2, position: { x: 2, y: 0 }, effects: [], hasSidekick: false,
        },
        {
          id: 'f-bot', ownerId: 'bot', heroId: 'h2', name: 'Bot', type: FighterType.HERO,
          health: 12, maxHealth: 12, movement: 2, position: { x: 3, y: 0 }, effects: [], hasSidekick: false,
        },
      ],
      decks: { human: { cards: [], drawPile: [] }, bot: { cards: [], drawPile: [] } },
      handZones: { human: { cards: [], maxSize: 7 }, bot: { cards: [], maxSize: 7 } },
      discardPiles: {
        human: [{
          id: 'def::0', cardId: 'def', name: 'Def', nameEn: 'Def', nameRu: 'Защита',
          cardType: CardType.DEFENSE, defenseValue: 2, effects: [],
        }],
        bot: [{
          id: 'atk::0', cardId: 'atk', name: 'Atk', nameEn: 'Atk', nameRu: 'Атака',
          cardType: CardType.ATTACK, attackValue: 4, effects: [],
        }],
      },
      boardState: createEmptyBoardState(6, 2),
      metadata: {
        lastActionAt: new Date(),
        lastActionBy: 'human',
        version: 10,
        actionsRemaining: 1,
        combatInfo: {
          attackerId: 'f-bot',
          defenderId: 'human',
          targetFighterId: 'f-human',
          attackerCardId: 'atk::0',
          defenderCardId: 'def::0',
          attackValue: 4,
          defenseValue: 2,
          startedAt: new Date(Date.now() - 500),
          timeoutAt: new Date(Date.now() + 10_000),
        },
      },
    } as GameState;

    const clone = (s: GameState): GameState =>
      JSON.parse(JSON.stringify(s), (k, v) =>
        k === 'timeoutAt' || k === 'startedAt' || k === 'lastActionAt' ? new Date(v as string) : v,
      ) as GameState;

    const stack = buildStack(
      {
        game: {
          findUnique: jest.fn().mockResolvedValue({
            mode: 'VS_AI',
            opponentId: 'bot',
            status: 'IN_PROGRESS',
          }),
        },
      },
      { getClient: () => ({}), setJsonex: jest.fn(), getJson: jest.fn(), del: jest.fn() } as any,
    );
    const stateService = {
      loadState: jest.fn(async () => clone(saved)),
      saveState: jest.fn(async (_id: string, st: GameState) => { saved = clone(st); }),
      filterPrivateData: (st: GameState) => st,
    };
    const lock = { withLockOptions: jest.fn(async (_k: string, fn: () => Promise<any>) => fn()) };
    const aiTurn = new AiTurnService(
      {
        game: {
          findUnique: jest.fn().mockResolvedValue({
            mode: 'VS_AI',
            opponentId: 'bot',
            status: 'IN_PROGRESS',
          }),
        },
      } as any,
      lock as any,
      stateService as any,
      { publishGameUpdate: jest.fn().mockResolvedValue(undefined) } as any,
      stack.executor,
      stack.decision,
    );
    const resolver = new GameActionsResolver(
      stateService as any,
      { publishGameUpdate: jest.fn().mockResolvedValue(undefined) } as any,
      lock as any,
      { scheduleAutoResolve: jest.fn(), cancelAutoResolve: jest.fn() } as any,
      stack.executor,
      aiTurn,
    );
    const guard = new CombatResolveGuard(stateService as any);
    const resolverWarn = jest.spyOn((resolver as any).logger, 'warn').mockImplementation(() => {});
    const aiWarn = jest.spyOn((aiTurn as any).logger, 'warn').mockImplementation(() => {});

    // 1. AI resolves combat first (seq 10 -> 11+)
    await aiTurn.maybeRunAiTurns('s10-race-1');
    expect(saved.metadata.lastCombat?.seq).toBeGreaterThan(10);

    // 2. Racing human resolveCombat with expectedSequenceNumber=10 passes guard and gets COMBAT_ALREADY_RESOLVED with 0 WARN
    const guardCtx = {
      getArgByIndex: (idx: number) =>
        idx === 1
          ? { input: { gameId: 's10-race-1', expectedSequenceNumber: 10 } }
          : idx === 2
            ? { req: { user: { id: 'human' } } }
            : undefined,
      getHandler: () => ({}),
    } as any;
    await expect(guard.canActivate(guardCtx)).resolves.toBe(true);

    let caught: unknown;
    try {
      await resolver.resolveCombat(
        { gameId: 's10-race-1', expectedSequenceNumber: 10 },
        { req: { user: { id: 'human' } } },
      );
    } catch (e) {
      caught = e;
    }
    expect(caught).toBeInstanceOf(GraphQLError);
    expect((caught as GraphQLError).extensions).toEqual({
      code: 'BAD_USER_INPUT',
      ruleCode: 'COMBAT_ALREADY_RESOLVED',
    });
    expect(resolverWarn).not.toHaveBeenCalled();
    expect(aiWarn).not.toHaveBeenCalled();
  });

  it('roster-cards-ru.json has 100% RU textRu coverage across all 36 UE5_READY heroes with 0 SMP emojis and unified Tesla/Golden Bat naming', () => {
    const rosterPath = path.join(__dirname, '../../prisma/data/roster-cards-ru.json');
    const rows = JSON.parse(fs.readFileSync(rosterPath, 'utf-8')) as Array<{
      key: string;
      nameRu: string;
      textRu?: string;
    }>;
    expect(rows.length).toBe(449);
    expect(Object.keys(HERO_RU)).toHaveLength(36);
    expect(HERO_RU['Golden Bat']).toBe('Золотой Крылан');

    const byKey = new Map(rows.map((r) => [r.key, r]));
    // Key BUG-LIVE-04 & BUG-LIVE-05 fixes
    expect(byKey.get('sinbad:regroup')?.textRu).toContain('ПОСЛЕ БОЯ:');
    expect(byKey.get('blackbeard:no-prey-no-pay')?.textRu).toContain('УСИЛИТЬ');
    expect(byKey.get('nikola-tesla:intense-experimentation')?.nameRu).toBe('Интенсивные исследования');
    expect(byKey.get('little-red:never-leave-the-path')?.nameRu).toBe('Не сходи с тропы [Шкура]');
    expect(byKey.get('little-red:never-leave-the-path')?.textRu).toContain('[Шкура]');
    expect(byKey.get('little-red:never-leave-the-path')?.textRu).toContain('[Аконит]');
    expect(byKey.get('little-red:never-leave-the-path')?.textRu).toContain('[Нож]');

    // Special roster effects use '-' separator so UE5 UmHudPending::SourceName matches catalog CardId
    const teslaEffects = specialRosterEffects(
      'nikola-tesla',
      { id: 'card-tesla-ie', name: 'Intense Experimentation' },
      [],
    );
    expect(teslaEffects[0]?.id).toMatch(/^card-tesla-ie-/);
    expect(teslaEffects[0]?.text).toBe('Интенсивные исследования');

    // Zero raw SMP emojis (> U+2600) and zero English combat headers across all 449 RU entries
    const enLeak = /\b(AFTER COMBAT|DURING COMBAT|IMMEDIATELY|You may BOOST)\b/i;
    for (const row of rows) {
      expect(row.nameRu.trim().length).toBeGreaterThan(0);
      expect(row.textRu).toBeDefined();
      for (const ch of `${row.nameRu}${row.textRu ?? ''}`) {
        expect(ch.codePointAt(0)!).toBeLessThanOrEqual(0x2600);
      }
      expect(enLeak.test(row.textRu ?? '')).toBe(false);
    }
  });
});
