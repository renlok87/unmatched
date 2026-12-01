/**
 * TBUG-003: Per-user GqlThrottlerGuard across ALL authenticated @Throttle mutations.
 *
 * Verifies against the real production AppModule ThrottlerModule config + APP_GUARD:
 *  1. Reflection guard-order check: EVERY @Throttle + GqlAuthGuard handler in
 *     GameResolver and GameActionsResolver declares GqlThrottlerGuard AFTER GqlAuthGuard.
 *  2. Two different JWT users sharing IP 127.0.0.1 have strictly independent buckets
 *     on startGame (5/min) and resolveCombat (20/min).
 *  3. GraphQL alias batching in a single HTTP POST still counts each alias individually
 *     (never collapsing aliases via req dedup and never double-counting).
 */
import 'reflect-metadata';
import { INestApplication, ValidationPipe } from '@nestjs/common';
import { GUARDS_METADATA } from '@nestjs/common/constants';
import { APP_GUARD } from '@nestjs/core';
import { Test } from '@nestjs/testing';
import { GraphQLModule } from '@nestjs/graphql';
import { ApolloDriver, ApolloDriverConfig } from '@nestjs/apollo';
import { ThrottlerModule, getOptionsToken } from '@nestjs/throttler';
import { AppModule } from '../../app.module';
import { GameResolver } from '../game.resolver';
import { GameActionsResolver } from './game-actions.resolver';
import { MatchmakingResolver } from '../../matchmaking/resolvers/matchmaking.resolver';
import { UsersResolver } from '../../users/users.resolver';
import { GameService } from '../game.service';
import { GameStateService } from '../game-state.service';
import { GameSubscriptionService } from '../game-subscription.service';
import { GameActionExecutorService } from '../../game-engine/services/game-action-executor.service';
import { DistributedLockService } from '../../common/services/distributed-lock.service';
import { CombatTimeoutService } from '../services/combat-timeout.service';
import { AiTurnService } from '../services/ai-turn.service';
import { PrismaService } from '../../database/prisma.service';
import { RedisService } from '../../redis/redis.service';
import { GqlAuthGuard } from '../../auth/guards/gql-auth.guard';
import {
  GqlThrottlerGuard,
  GameInProgressGuard,
  GamePlayerGuard,
  ActionPhaseGuard,
  DefensePlayGuard,
  CombatResolveGuard,
} from '../guards';
import { GamePhase } from '../dto';

/* eslint-disable @typescript-eslint/no-explicit-any */
/* eslint-disable @typescript-eslint/no-unsafe-assignment */

const THROTTLER_MODULE_OPTIONS_TOKEN = getOptionsToken();

function productionThrottlerOptions(): any {
  const imports: any[] = Reflect.getMetadata('imports', AppModule) ?? [];
  for (const imported of imports) {
    for (const provider of imported?.providers ?? []) {
      if (provider?.provide === THROTTLER_MODULE_OPTIONS_TOKEN && provider?.useValue) {
        return provider.useValue;
      }
    }
  }
  throw new Error('AppModule no longer registers ThrottlerModule.forRoot');
}

function throttleLimitOf(proto: object, methodName: string): number {
  const fn = (proto as Record<string, unknown>)[methodName];
  const limit = Reflect.getMetadata('THROTTLER:LIMITdefault', fn as object);
  if (typeof limit !== 'number') {
    throw new Error(`${proto.constructor.name}.${methodName} is missing @Throttle default limit`);
  }
  return limit;
}

function hasAnyThrottleMetadata(target: object): boolean {
  return Reflect.getMetadataKeys(target).some(
    (key) => typeof key === 'string' && key.startsWith('THROTTLER:LIMIT'),
  );
}

describe('TBUG-003: GUARDS_METADATA reflection across all authenticated @Throttle resolvers', () => {
  it('places GqlThrottlerGuard strictly AFTER GqlAuthGuard on EVERY @Throttle + GqlAuthGuard handler', () => {
    const resolvers = [
      { cls: GameResolver, minThrottledHandlers: 9 }, // gameByCode + 8 lobby mutations
      { cls: GameActionsResolver, minThrottledHandlers: 14 }, // all 14 gameplay mutations
      { cls: MatchmakingResolver, minThrottledHandlers: 1 }, // joinQueue
      { cls: UsersResolver, minThrottledHandlers: 6 }, // updateProfile, updateSettings, changePassword, deleteAccount, uploadAvatar, removeAvatar
    ];

    for (const { cls, minThrottledHandlers } of resolvers) {
      const classGuards: unknown[] = Reflect.getMetadata(GUARDS_METADATA, cls) ?? [];
      const proto = cls.prototype as unknown as Record<string, unknown>;
      const checked: string[] = [];

      for (const prop of Object.getOwnPropertyNames(proto)) {
        if (prop === 'constructor') continue;
        const fn = proto[prop];
        if (typeof fn !== 'function') continue;
        if (!hasAnyThrottleMetadata(fn)) continue;

        const methodGuards: unknown[] = Reflect.getMetadata(GUARDS_METADATA, fn) ?? [];
        const allGuards = [...classGuards, ...methodGuards];
        const authIdx = allGuards.indexOf(GqlAuthGuard);
        const throttleIdx = allGuards.indexOf(GqlThrottlerGuard);

        expect({ resolver: cls.name, handler: prop, authIdx, throttleIdx }).toEqual(
          expect.objectContaining({
            authIdx: expect.any(Number),
            throttleIdx: expect.any(Number),
          }),
        );
        expect(authIdx).toBeGreaterThanOrEqual(0);
        expect(throttleIdx).toBeGreaterThan(authIdx);
        checked.push(prop);
      }

      expect(checked.length).toBeGreaterThanOrEqual(minThrottledHandlers);
    }
  });
});

describe('TBUG-003: per-user throttle buckets & alias batching on startGame / resolveCombat', () => {
  let app: INestApplication;
  let url: string;
  let startGameLimit: number;
  let resolveCombatLimit: number;
  let startGameMock: jest.Mock;
  let resolveCombatMock: jest.Mock;

  const stubGameResponse = {
    id: 'g1',
    code: 'ABCDEF',
    status: 'IN_PROGRESS',
    mode: 'ONE_V_ONE',
    hostId: 'user-a',
    opponentId: 'user-b',
    boardId: 'board1',
    boardState: null,
    createdAt: new Date(),
    updatedAt: new Date(),
    startedAt: new Date(),
    endedAt: null,
    winnerId: null,
    version: 1,
    players: [],
    phase: null,
    currentTurn: null,
  };

  const stubState = {
    gameId: 'g1',
    sequenceNumber: 2,
    phase: GamePhase.ACTION_MANEUVER,
    turnCount: 1,
    currentTurnPlayerId: 'user-a',
    players: [],
    fighters: [],
    decks: {},
    discardPiles: {},
    handZones: {},
    boardState: { width: 1, height: 1, cells: [] },
    metadata: { lastActionAt: new Date(), lastActionBy: 'user-a', version: 1 },
  };

  beforeAll(async () => {
    startGameLimit = throttleLimitOf(GameResolver.prototype, 'startGame');
    resolveCombatLimit = throttleLimitOf(GameActionsResolver.prototype, 'resolveCombat');
    startGameMock = jest.fn(async () => stubGameResponse);
    resolveCombatMock = jest.fn(async () => ({ success: true, gameState: stubState }));

    const module = await Test.createTestingModule({
      imports: [
        GraphQLModule.forRoot<ApolloDriverConfig>({
          driver: ApolloDriver,
          autoSchemaFile: true,
          csrfPrevention: false,
          context: (ctx: any) => ({ req: ctx.req, res: ctx.res }),
        }),
        ThrottlerModule.forRoot(productionThrottlerOptions()),
      ],
      providers: [
        GameResolver,
        GameActionsResolver,
        GqlThrottlerGuard,
        { provide: APP_GUARD, useExisting: GqlThrottlerGuard },
        {
          provide: GameService,
          useValue: {
            startGame: startGameMock,
            checkGameAccess: async () => undefined,
            requireParticipation: async () => undefined,
          },
        },
        {
          provide: GameStateService,
          useValue: {
            loadState: async () => ({ ...stubState, sequenceNumber: 1 }),
            saveState: async () => undefined,
            filterPrivateData: (s: any) => s,
          },
        },
        {
          provide: GameSubscriptionService,
          useValue: { publishGameUpdate: async () => undefined },
        },
        {
          provide: DistributedLockService,
          useValue: { withLockOptions: async (_k: string, fn: () => Promise<any>) => fn() },
        },
        {
          provide: CombatTimeoutService,
          useValue: {
            scheduleAutoResolve: async () => undefined,
            cancelAutoResolve: async () => undefined,
          },
        },
        {
          provide: GameActionExecutorService,
          useValue: {
            executeResolveCombat: resolveCombatMock,
          },
        },
        {
          provide: AiTurnService,
          useValue: { maybeRunAiTurns: async () => undefined },
        },
        { provide: PrismaService, useValue: {} },
        { provide: RedisService, useValue: {} },
      ],
    })
      .overrideGuard(GqlAuthGuard)
      .useValue({
        canActivate: (context: any) => {
          const req = context.getArgByIndex(2).req;
          const userId = req.headers['x-fixture-user'];
          if (!userId) return false;
          req.user = { id: userId };
          return true;
        },
      })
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
    url = await app.getUrl();
  }, 15000);

  afterAll(async () => {
    await app?.close();
  });

  async function gql(user: string, query: string, variables?: Record<string, unknown>): Promise<any> {
    const response = await fetch(`${url}/graphql`, {
      method: 'POST',
      headers: {
        'content-type': 'application/json',
        'x-fixture-user': user,
      },
      body: JSON.stringify({ query, variables }),
    });
    return (await response.json()) as any;
  }

  it('gives two JWT users on identical 127.0.0.1 IP independent startGame buckets', async () => {
    const query = 'mutation Start($gameId: String!) { startGame(gameId: $gameId) { id status } }';

    for (let i = 0; i < startGameLimit; i++) {
      const ok = await gql('start-user-a', query, { gameId: 'g1' });
      expect(ok.errors).toBeUndefined();
      expect(ok.data.startGame.id).toBe('g1');
    }

    const blocked = await gql('start-user-a', query, { gameId: 'g1' });
    expect(blocked.errors).toBeDefined();
    expect(String(blocked.errors[0]?.message)).toMatch(/Throttler|Too Many Requests|429/i);

    // Second JWT user on the exact same localhost IP is completely unaffected.
    const userB = await gql('start-user-b', query, { gameId: 'g1' });
    expect(userB.errors).toBeUndefined();
    expect(userB.data.startGame.id).toBe('g1');
  });

  it('gives two JWT users on identical 127.0.0.1 IP independent resolveCombat buckets', async () => {
    const query =
      'mutation Resolve($input: ResolveCombatDto!) { resolveCombat(input: $input) { sequenceNumber } }';

    for (let i = 0; i < resolveCombatLimit; i++) {
      const ok = await gql('combat-user-a', query, { input: { gameId: 'g1' } });
      expect(ok.errors).toBeUndefined();
      expect(ok.data.resolveCombat.sequenceNumber).toBe(2);
    }

    const blocked = await gql('combat-user-a', query, { input: { gameId: 'g1' } });
    expect(blocked.errors).toBeDefined();
    expect(String(blocked.errors[0]?.message)).toMatch(/Throttler|Too Many Requests|429/i);

    const userB = await gql('combat-user-b', query, { input: { gameId: 'g1' } });
    expect(userB.errors).toBeUndefined();
    expect(userB.data.resolveCombat.sequenceNumber).toBe(2);
  });

  it('counts every GraphQL alias on startGame individually and throttles alias limit+1', async () => {
    startGameMock.mockClear();
    const selections = Array.from(
      { length: startGameLimit + 1 },
      (_, i) => `s${i}: startGame(gameId: "g1") { id }`,
    ).join('\n');
    const payload = await gql('alias-start-user', `mutation BatchedStart { ${selections} }`);

    expect(Array.isArray(payload.errors)).toBe(true);
    expect(payload.errors.length).toBe(1);
    expect(String(payload.errors[0]?.message)).toMatch(/Throttler|Too Many Requests|429/i);
    // GraphQL executes root mutation fields serially: aliases s0..s(limit-1) execute,
    // and alias s(limit) fails with 429 (proving 1 hit per alias: neither 0 nor 2).
    expect(payload.errors[0]?.path).toEqual([`s${startGameLimit}`]);
    expect(startGameMock).toHaveBeenCalledTimes(startGameLimit);
  });

  it('counts every GraphQL alias on resolveCombat individually and throttles alias limit+1', async () => {
    resolveCombatMock.mockClear();
    const selections = Array.from(
      { length: resolveCombatLimit + 1 },
      (_, i) => `r${i}: resolveCombat(input: { gameId: "g1" }) { sequenceNumber }`,
    ).join('\n');
    const payload = await gql('alias-combat-user', `mutation BatchedResolve { ${selections} }`);

    expect(Array.isArray(payload.errors)).toBe(true);
    expect(payload.errors.length).toBe(1);
    expect(String(payload.errors[0]?.message)).toMatch(/Throttler|Too Many Requests|429/i);
    expect(payload.errors[0]?.path).toEqual([`r${resolveCombatLimit}`]);
    expect(resolveCombatMock).toHaveBeenCalledTimes(resolveCombatLimit);
  });
});
