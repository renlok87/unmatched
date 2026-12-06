/**
 * TBUG-004: Redis lock contention -> GraphQL CONFLICT (never INTERNAL_SERVER_ERROR)
 * in both development and production error formatting, plus AiTurnService contention
 * deferral and TBUG-017 saveState conditional updateMany regression coverage.
 */
import 'reflect-metadata';
import { INestApplication, ValidationPipe } from '@nestjs/common';
import { Test } from '@nestjs/testing';
import { GraphQLModule } from '@nestjs/graphql';
import { ApolloDriver, ApolloDriverConfig } from '@nestjs/apollo';
import { GraphQLError } from 'graphql';
import { GameActionsResolver } from './game-actions.resolver';
import { GameResolver } from '../game.resolver';
import { GameStateService, type GameState } from '../game-state.service';
import { GameSubscriptionService } from '../game-subscription.service';
import { GameService } from '../game.service';
import { GameActionExecutorService } from '../../game-engine/services/game-action-executor.service';
import {
  DistributedLockService,
  LockAcquisitionError,
} from '../../common/services/distributed-lock.service';
import { CombatTimeoutService } from '../services/combat-timeout.service';
import { AiTurnService } from '../services/ai-turn.service';
import { PrismaService } from '../../database/prisma.service';
import { RedisService } from '../../redis/redis.service';
import { formatGraphqlError } from '../../graphql/graphql.module';
import { GqlAuthGuard } from '../../auth/guards/gql-auth.guard';
import {
  GqlThrottlerGuard,
  GameInProgressGuard,
  GamePlayerGuard,
  ActionPhaseGuard,
  DefensePlayGuard,
  CombatResolveGuard,
} from '../guards';
import { GamePhase, GameStatus } from '../dto';
import { ConcurrentModificationException } from '../exceptions/game.exceptions';
import { createEmptyBoardState, FighterType, CardType } from '../../game-engine/models';

/* eslint-disable @typescript-eslint/no-explicit-any */
/* eslint-disable @typescript-eslint/no-unsafe-assignment */

describe('TBUG-004: DistributedLockService throws typed LockAcquisitionError', () => {
  it('throws LockAcquisitionError when Redis NX lock cannot be acquired', async () => {
    const fakeRedis = {
      getClient: () => ({
        set: jest.fn().mockResolvedValue(null),
      }),
    };
    const lockService = new DistributedLockService(fakeRedis as any);

    let caught: unknown;
    try {
      await lockService.withLockOptions('game:g-locked', async () => 'ok', {
        ttl: 1000,
        retryCount: 0,
      });
    } catch (err) {
      caught = err;
    }

    expect(caught).toBeInstanceOf(LockAcquisitionError);
    expect(caught).toBeInstanceOf(Error);
    expect((caught as LockAcquisitionError).lockKey).toBe('game:g-locked');
    expect((caught as Error).message).toBe('Could not acquire lock: game:g-locked');
  });
});

describe('TBUG-004: GameActionsResolver lock contention -> CONFLICT in dev and prod', () => {
  it('passes increased lock retry budget { ttl: 10000, retryCount: 5, retryDelay: 120 }', async () => {
    const state = {
      gameId: 'g1',
      sequenceNumber: 2,
      phase: GamePhase.ACTION_MANEUVER,
      turnCount: 1,
      currentTurnPlayerId: 'u1',
      players: [],
      fighters: [],
      decks: {},
      discardPiles: {},
      handZones: {},
      boardState: createEmptyBoardState(2, 2),
      metadata: { lastActionAt: new Date(), lastActionBy: 'u1', version: 1 },
    };
    const lock = {
      withLockOptions: jest.fn().mockImplementation(async (_k: string, fn: () => Promise<any>) => fn()),
    };
    const resolver = new GameActionsResolver(
      {
        loadState: jest.fn().mockResolvedValue({ ...state, sequenceNumber: 1 }),
        saveState: jest.fn().mockResolvedValue(undefined),
        filterPrivateData: (s: any) => s,
      } as any,
      { publishGameUpdate: jest.fn().mockResolvedValue(undefined) } as any,
      lock as any,
      { scheduleAutoResolve: jest.fn(), cancelAutoResolve: jest.fn() } as any,
      { executeResolveCombat: jest.fn().mockResolvedValue({ success: true, gameState: state }) } as any,
      { maybeRunAiTurns: jest.fn().mockResolvedValue(undefined) } as any,
    );

    await resolver.resolveCombat({ gameId: 'g1' }, { req: { user: { id: 'u1' } } });

    expect(lock.withLockOptions).toHaveBeenCalledWith('game:g1', expect.any(Function), {
      ttl: 10000,
      retryCount: 5,
      retryDelay: 120,
    });
  });

  it.each(['development', 'production'] as const)(
    'returns canonical CONFLICT + STATE_CHANGED (never INTERNAL_SERVER_ERROR) over HTTP in %s mode',
    async (nodeEnv) => {
      const prevEnv = process.env.NODE_ENV;
      const errSpy = jest.spyOn(console, 'error').mockImplementation(() => {});
      process.env.NODE_ENV = nodeEnv;
      let app: INestApplication | undefined;

      try {
        const module = await Test.createTestingModule({
          imports: [
            GraphQLModule.forRoot<ApolloDriverConfig>({
              driver: ApolloDriver,
              autoSchemaFile: true,
              csrfPrevention: false,
              context: (ctx: any) => ({ req: ctx.req }),
              includeStacktraceInErrorResponses: false,
              formatError: formatGraphqlError,
            }),
          ],
          providers: [
            GameActionsResolver,
            GameResolver,
            { provide: GameService, useValue: {} },
            { provide: GameStateService, useValue: {} },
            { provide: GameSubscriptionService, useValue: {} },
            {
              provide: DistributedLockService,
              useValue: {
                withLockOptions: jest.fn().mockRejectedValue(new LockAcquisitionError('game:g-busy')),
              },
            },
            { provide: CombatTimeoutService, useValue: {} },
            { provide: GameActionExecutorService, useValue: {} },
            { provide: AiTurnService, useValue: { maybeRunAiTurns: jest.fn() } },
            { provide: PrismaService, useValue: {} },
            { provide: RedisService, useValue: {} },
          ],
        })
          .overrideGuard(GqlAuthGuard)
          .useValue({
            canActivate: (context: any) => {
              const req = context.getArgByIndex(2).req;
              req.user = { id: 'u1' };
              return true;
            },
          })
          .overrideGuard(GqlThrottlerGuard)
          .useValue({ canActivate: () => true })
          .overrideGuard(GameInProgressGuard)
          .useValue({ canActivate: () => true })
          .overrideGuard(GamePlayerGuard)
          .useValue({ canActivate: () => true })
          .overrideGuard(ActionPhaseGuard)
          .useValue({ canActivate: () => true })
          .overrideGuard(DefensePlayGuard)
          .useValue({ canActivate: () => true })
          .overrideGuard(CombatResolveGuard)
          .useValue({ canActivate: () => true })
          .compile();

        app = module.createNestApplication();
        app.useLogger(false);
        app.useGlobalPipes(new ValidationPipe({ transform: true, whitelist: true }));
        await app.listen(0, '127.0.0.1');
        const url = await app.getUrl();

        const response = await fetch(`${url}/graphql`, {
          method: 'POST',
          headers: { 'content-type': 'application/json' },
          body: JSON.stringify({
            query:
              'mutation Resolve($input: ResolveCombatDto!) { resolveCombat(input: $input) { sequenceNumber } }',
            variables: { input: { gameId: 'g-busy' } },
          }),
        });
        const body = (await response.json()) as any;

        expect(body.errors).toHaveLength(1);
        expect(body.errors[0].extensions.code).toBe('CONFLICT');
        expect(body.errors[0].extensions.code).not.toBe('INTERNAL_SERVER_ERROR');
        expect(body.errors[0].extensions.ruleCode).toBe('STATE_CHANGED');
        expect(body.errors[0].message).toBe('Игра обрабатывает другое действие — повторите запрос');
      } finally {
        await app?.close();
        process.env.NODE_ENV = prevEnv;
        errSpy.mockRestore();
      }
    },
    15000,
  );

  it('maps LockAcquisitionError directly to GraphQLError CONFLICT with STATE_CHANGED', async () => {
    const resolver = new GameActionsResolver(
      {} as any,
      {} as any,
      {
        withLockOptions: jest.fn().mockRejectedValue(new LockAcquisitionError('game:g2')),
      } as any,
      {} as any,
      {} as any,
      { maybeRunAiTurns: jest.fn() } as any,
    );

    let caught: unknown;
    try {
      await resolver.resolveCombat({ gameId: 'g2' }, { req: { user: { id: 'u1' } } });
    } catch (err) {
      caught = err;
    }

    expect(caught).toBeInstanceOf(GraphQLError);
    expect((caught as GraphQLError).extensions).toEqual({
      code: 'CONFLICT',
      ruleCode: 'STATE_CHANGED',
    });
  });
});

describe('TBUG-004: AiTurnService defers cleanly on LockAcquisitionError', () => {
  const makeState = (seq: number, phase = GamePhase.ACTION_MANEUVER): GameState =>
    ({
      gameId: 'g-ai',
      sequenceNumber: seq,
      phase,
      turnCount: 1,
      currentTurnPlayerId: 'ai',
      players: [
        { userId: 'human', heroId: 'h1', health: 10, maxHealth: 10, fighterIds: ['f1'], isAlive: true },
        { userId: 'ai', heroId: 'h2', health: 10, maxHealth: 10, fighterIds: ['f2'], isAlive: true },
      ],
      fighters: [
        {
          id: 'f1',
          ownerId: 'human',
          heroId: 'h1',
          name: 'H1',
          type: FighterType.HERO,
          health: 10,
          maxHealth: 10,
          movement: 2,
          position: { x: 0, y: 0 },
          effects: [],
          hasSidekick: false,
        },
        {
          id: 'f2',
          ownerId: 'ai',
          heroId: 'h2',
          name: 'H2',
          type: FighterType.HERO,
          health: 10,
          maxHealth: 10,
          movement: 2,
          position: { x: 1, y: 0 },
          effects: [],
          hasSidekick: false,
        },
      ],
      decks: { human: { cards: [], drawPile: [] }, ai: { cards: [], drawPile: [] } },
      handZones: { human: { cards: [], maxSize: 7 }, ai: { cards: [], maxSize: 7 } },
      discardPiles: { human: [], ai: [] },
      boardState: createEmptyBoardState(2, 2),
      metadata: { lastActionAt: new Date(), lastActionBy: 'human', version: 1, actionsRemaining: 0 },
    }) as GameState;

  it('retries cleanly on transient LockAcquisitionError without noisy warn/error logs', async () => {
    let attempts = 0;
    const lock = {
      withLockOptions: jest.fn(async (_key: string, fn: () => Promise<boolean>) => {
        attempts += 1;
        if (attempts === 1) {
          throw new LockAcquisitionError('game:g-ai');
        }
        return fn();
      }),
    };
    const nextState = { ...makeState(2), currentTurnPlayerId: 'human' };
    const saved: GameState[] = [];
    const service = new AiTurnService(
      {
        game: {
          findUnique: jest.fn().mockResolvedValue({
            mode: 'VS_AI',
            opponentId: 'ai',
            status: 'IN_PROGRESS',
          }),
        },
      } as any,
      lock as any,
      {
        loadState: jest.fn().mockImplementation(async () => (saved.length ? saved[saved.length - 1] : makeState(1))),
        saveState: jest.fn(async (_g: string, st: GameState) => {
          saved.push(st);
        }),
      } as any,
      { publishGameUpdate: jest.fn().mockResolvedValue(undefined) } as any,
      {
        executeEndTurn: jest.fn().mockResolvedValue({ success: true, gameState: nextState }),
      } as any,
      {
        decide: jest.fn((st: GameState) =>
          st.currentTurnPlayerId === 'ai' ? { kind: 'endTurn' } : null,
        ),
      } as any,
    );

    const warnSpy = jest.spyOn((service as any).logger, 'warn').mockImplementation(() => {});
    const errSpy = jest.spyOn((service as any).logger, 'error').mockImplementation(() => {});

    await expect(service.maybeRunAiTurns('g-ai')).resolves.toBeUndefined();

    expect(attempts).toBeGreaterThanOrEqual(2);
    expect(saved).toHaveLength(1);
    expect(saved[0].currentTurnPlayerId).toBe('human');
    expect(warnSpy).not.toHaveBeenCalled();
    expect(errSpy).not.toHaveBeenCalled();
  });

  it('exits cleanly without infinite loop or noisy logs when lock stays persistently unavailable', async () => {
    const lock = {
      withLockOptions: jest.fn().mockRejectedValue(new LockAcquisitionError('game:g-ai')),
    };
    const service = new AiTurnService(
      {
        game: {
          findUnique: jest.fn().mockResolvedValue({
            mode: 'VS_AI',
            opponentId: 'ai',
            status: 'IN_PROGRESS',
          }),
        },
      } as any,
      lock as any,
      {} as any,
      {} as any,
      {} as any,
      {} as any,
    );

    const warnSpy = jest.spyOn((service as any).logger, 'warn').mockImplementation(() => {});
    const errSpy = jest.spyOn((service as any).logger, 'error').mockImplementation(() => {});

    await expect(service.maybeRunAiTurns('g-ai')).resolves.toBeUndefined();

    expect(lock.withLockOptions.mock.calls.length).toBeGreaterThanOrEqual(1);
    expect(lock.withLockOptions.mock.calls.length).toBeLessThanOrEqual(4);
    expect(warnSpy).not.toHaveBeenCalled();
    expect(errSpy).not.toHaveBeenCalled();
  });
});

describe('TBUG-017: saveState conditional updateMany eliminates redundant full-JSON read', () => {
  const sampleState = (seq: number): GameState =>
    ({
      gameId: 'g-perf',
      sequenceNumber: seq,
      phase: GamePhase.ACTION_MANEUVER,
      turnCount: 1,
      currentTurnPlayerId: 'p1',
      players: [
        { userId: 'p1', heroId: 'h1', health: 10, maxHealth: 10, fighterIds: ['f1'], isAlive: true },
        { userId: 'p2', heroId: 'h2', health: 10, maxHealth: 10, fighterIds: ['f2'], isAlive: true },
      ],
      fighters: [
        {
          id: 'f1',
          ownerId: 'p1',
          heroId: 'h1',
          name: 'Hero 1',
          type: FighterType.HERO,
          health: 10,
          maxHealth: 10,
          position: { x: 0, y: 0 },
          effects: [],
          hasSidekick: false,
        },
      ],
      decks: { p1: { cards: [], drawPile: [] }, p2: { cards: [], drawPile: [] } },
      discardPiles: { p1: [], p2: [] },
      handZones: {
        p1: {
          cards: [
            {
              id: 'c1',
              cardId: 'c1',
              name: 'Card',
              nameEn: 'Card',
              nameRu: 'Карта',
              cardType: CardType.ATTACK,
              isVisible: true,
            },
          ],
          maxSize: 7,
        },
        p2: { cards: [], maxSize: 7 },
      },
      boardState: createEmptyBoardState(2, 2),
      metadata: { lastActionAt: new Date(), lastActionBy: 'p1', version: 1 },
    }) as GameState;

  it('uses conditional tx.gameState.updateMany for seq > 1 without calling findUnique or upsert', async () => {
    const gameStateUpdateMany = jest.fn().mockResolvedValue({ count: 1 });
    const gameStateFindUnique = jest.fn();
    const gameStateUpsert = jest.fn();
    const gameFindUnique = jest.fn().mockResolvedValue({ status: GameStatus.IN_PROGRESS, version: 5 });
    const prisma: any = {
      game: { findUnique: gameFindUnique },
      $transaction: jest.fn(async (cb: (tx: any) => Promise<void>) =>
        cb({
          game: { updateMany: jest.fn().mockResolvedValue({ count: 1 }) },
          gameState: {
            updateMany: gameStateUpdateMany,
            findUnique: gameStateFindUnique,
            upsert: gameStateUpsert,
          },
        }),
      ),
    };
    const redis: any = { setJsonex: jest.fn().mockResolvedValue('OK'), del: jest.fn() };
    const subs: any = { publishGameUpdate: jest.fn().mockResolvedValue(undefined) };
    const service = new GameStateService(prisma, redis, subs);

    await service.saveState('g-perf', sampleState(5));

    expect(gameStateUpdateMany).toHaveBeenCalledTimes(1);
    expect(gameStateUpdateMany).toHaveBeenCalledWith(
      expect.objectContaining({
        where: { gameId: 'g-perf', sequenceNumber: 4 },
        data: expect.objectContaining({ sequenceNumber: 5 }),
      }),
    );
    expect(gameStateFindUnique).not.toHaveBeenCalled();
    expect(gameStateUpsert).not.toHaveBeenCalled();
    // Only 1 post-cache freshness check (selecting status/version, no JSON blob), down from 3.
    expect(gameFindUnique).toHaveBeenCalledTimes(1);
    expect(subs.publishGameUpdate).toHaveBeenCalledTimes(1);
  });

  it('selects only sequenceNumber and throws ConcurrentModificationException when conditional updateMany matches 0 rows', async () => {
    const gameStateUpdateMany = jest.fn().mockResolvedValue({ count: 0 });
    const gameStateFindUnique = jest.fn().mockResolvedValue({ sequenceNumber: 6 });
    const gameStateUpsert = jest.fn();
    const prisma: any = {
      $transaction: jest.fn(async (cb: (tx: any) => Promise<void>) =>
        cb({
          game: { updateMany: jest.fn().mockResolvedValue({ count: 1 }) },
          gameState: {
            updateMany: gameStateUpdateMany,
            findUnique: gameStateFindUnique,
            upsert: gameStateUpsert,
          },
        }),
      ),
    };
    const service = new GameStateService(prisma, { setJsonex: jest.fn(), del: jest.fn() } as any);

    await expect(service.saveState('g-perf', sampleState(5))).rejects.toThrow(
      ConcurrentModificationException,
    );
    expect(gameStateFindUnique).toHaveBeenCalledWith({
      where: { gameId: 'g-perf' },
      select: { sequenceNumber: true },
    });
    expect(gameStateUpsert).not.toHaveBeenCalled();
  });
});

describe('BUG-LIVE-02 & BUG-LIVE-03: VS_AI concurrent resolveCombat & pendingEffects race', () => {
  const makePostCombatState = (seq: number, lastCombatSeq: number): GameState =>
    ({
      gameId: 'g-race',
      sequenceNumber: seq,
      phase: GamePhase.ACTION_MANEUVER,
      turnCount: 2,
      currentTurnPlayerId: 'human',
      players: [
        { userId: 'human', heroId: 'h1', health: 10, maxHealth: 10, fighterIds: ['f1'], isAlive: true },
        { userId: 'ai', heroId: 'h2', health: 10, maxHealth: 10, fighterIds: ['f2'], isAlive: true },
      ],
      fighters: [
        {
          id: 'f1',
          ownerId: 'human',
          heroId: 'h1',
          name: 'H1',
          type: FighterType.HERO,
          health: 10,
          maxHealth: 10,
          movement: 2,
          position: { x: 0, y: 0 },
          effects: [],
          hasSidekick: false,
        },
        {
          id: 'f2',
          ownerId: 'ai',
          heroId: 'h2',
          name: 'H2',
          type: FighterType.HERO,
          health: 10,
          maxHealth: 10,
          movement: 2,
          position: { x: 1, y: 0 },
          effects: [],
          hasSidekick: false,
        },
      ],
      decks: { human: { cards: [], drawPile: [] }, ai: { cards: [], drawPile: [] } },
      handZones: { human: { cards: [], maxSize: 7 }, ai: { cards: [], maxSize: 7 } },
      discardPiles: { human: [], ai: [] },
      boardState: createEmptyBoardState(2, 2),
      metadata: {
        lastActionAt: new Date(),
        lastActionBy: 'ai',
        version: seq,
        actionsRemaining: 1,
        lastCombat: {
          n: 1,
          seq: lastCombatSeq,
          attackerFighterId: 'f2',
          targetFighterId: 'f1',
          attackerPlayerId: 'ai',
          defenderPlayerId: 'human',
          attackerCardId: 'c-atk::0',
          defenderCardId: 'c-def::0',
          finalAttack: 3,
          finalDefense: 2,
          defenderDamage: 1,
          attackerWon: true,
          attackerCardCancelled: false,
          defenderCardCancelled: false,
          appliedEffects: [],
        },
      },
    }) as GameState;

  const mockGuardCtx = (userId: string, input: Record<string, unknown>) =>
    ({
      getArgByIndex: (idx: number) => (idx === 1 ? { input } : idx === 2 ? { req: { user: { id: userId } } } : undefined),
      getHandler: () => ({}),
    }) as any;

  it('CombatResolveGuard allows verified stale-seq resolveCombat race through while rejecting illegal calls', async () => {
    const state = makePostCombatState(11, 11);
    const guard = new CombatResolveGuard({ loadState: jest.fn().mockResolvedValue(state) } as any);

    // Verified race: client sent expectedSequenceNumber=10 while combat resolved at seq=11
    await expect(
      guard.canActivate(mockGuardCtx('human', { gameId: 'g-race', expectedSequenceNumber: 10 })),
    ).resolves.toBe(true);

    // Illegal: current seq (client already knows phase is ACTION_MANEUVER)
    await expect(
      guard.canActivate(mockGuardCtx('human', { gameId: 'g-race', expectedSequenceNumber: 11 })),
    ).rejects.toThrow('Invalid phase for combat resolve. Current: ACTION_MANEUVER');

    // Illegal: omitted expectedSequenceNumber outside combat
    await expect(
      guard.canActivate(mockGuardCtx('human', { gameId: 'g-race' })),
    ).rejects.toThrow('Invalid phase for combat resolve. Current: ACTION_MANEUVER');

    // Illegal: non-participant
    await expect(
      guard.canActivate(mockGuardCtx('outsider', { gameId: 'g-race', expectedSequenceNumber: 10 })),
    ).rejects.toThrow('Invalid phase for combat resolve. Current: ACTION_MANEUVER');

    // Illegal: no combat resolved after expectedSequenceNumber (lastCombat.seq === 8 <= 10)
    const olderCombatGuard = new CombatResolveGuard({
      loadState: jest.fn().mockResolvedValue(makePostCombatState(12, 8)),
    } as any);
    await expect(
      olderCombatGuard.canActivate(mockGuardCtx('human', { gameId: 'g-race', expectedSequenceNumber: 10 })),
    ).rejects.toThrow('Invalid phase for combat resolve. Current: ACTION_MANEUVER');
  });

  it('GameActionsResolver returns COMBAT_ALREADY_RESOLVED & PENDING_CHOICE_OPEN with 0 WARN in VS_AI, preserving WARN in PvP', async () => {
    const makeResolver = (isVsAi: boolean, execResult: any) =>
      new GameActionsResolver(
        { loadState: jest.fn().mockResolvedValue(makePostCombatState(11, 11)) } as any,
        {} as any,
        { withLockOptions: jest.fn(async (_k: string, fn: () => Promise<any>) => fn()) } as any,
        {} as any,
        { executeResolveCombat: jest.fn().mockResolvedValue(execResult) } as any,
        { maybeRunAiTurns: jest.fn(), isVsAiGame: jest.fn().mockResolvedValue(isVsAi) } as any,
      );

    // VS_AI COMBAT_ALREADY_RESOLVED -> 0 WARN, logged at debug
    const vsAiResolved = makeResolver(true, {
      success: false,
      error: 'Combat has already been resolved',
      code: 'COMBAT_ALREADY_RESOLVED',
    });
    const warn1 = jest.spyOn((vsAiResolved as any).logger, 'warn').mockImplementation(() => {});
    const debug1 = jest.spyOn((vsAiResolved as any).logger, 'debug').mockImplementation(() => {});
    let err1: unknown;
    try {
      await vsAiResolved.resolveCombat(
        { gameId: 'g-race', expectedSequenceNumber: 10 },
        { req: { user: { id: 'human' } } },
      );
    } catch (e) {
      err1 = e;
    }
    expect(err1).toBeInstanceOf(GraphQLError);
    expect((err1 as GraphQLError).extensions).toEqual({
      code: 'BAD_USER_INPUT',
      ruleCode: 'COMBAT_ALREADY_RESOLVED',
    });
    expect(warn1).not.toHaveBeenCalled();
    expect(debug1).toHaveBeenCalledTimes(1);

    // VS_AI PENDING_CHOICE_OPEN -> 0 WARN, logged at debug
    const vsAiPending = makeResolver(true, {
      success: false,
      error: 'Resolve the pending choice first',
      code: 'PENDING_CHOICE_OPEN',
    });
    const warn2 = jest.spyOn((vsAiPending as any).logger, 'warn').mockImplementation(() => {});
    const debug2 = jest.spyOn((vsAiPending as any).logger, 'debug').mockImplementation(() => {});
    let err2: unknown;
    try {
      await vsAiPending.resolveCombat({ gameId: 'g-race' }, { req: { user: { id: 'human' } } });
    } catch (e) {
      err2 = e;
    }
    expect(err2).toBeInstanceOf(GraphQLError);
    expect((err2 as GraphQLError).extensions).toEqual({
      code: 'BAD_USER_INPUT',
      ruleCode: 'PENDING_CHOICE_OPEN',
    });
    expect(warn2).not.toHaveBeenCalled();
    expect(debug2).toHaveBeenCalledTimes(1);

    // Non-VS_AI (1v1 PvP) PENDING_CHOICE_OPEN -> keeps WARN
    const pvpPending = makeResolver(false, {
      success: false,
      error: 'Resolve the pending choice first',
      code: 'PENDING_CHOICE_OPEN',
    });
    const warn3 = jest.spyOn((pvpPending as any).logger, 'warn').mockImplementation(() => {});
    await expect(
      pvpPending.resolveCombat({ gameId: 'g-pvp' }, { req: { user: { id: 'human' } } }),
    ).rejects.toBeInstanceOf(GraphQLError);
    expect(warn3).toHaveBeenCalledTimes(1);
  });
});
