/**
 * Audit Remediation Regression Suite (2026-12-01)
 *
 * Covers the P0/P1 backend security, concurrency, GraphQL contract,
 * and game-engine fixes across Waves 1, 2 (Track A), and 3A:
 * - AUD-P0-01: AuthResolver.logout guard + non-empty userId validation + jti blacklist
 * - AUD-P0-02 & AUD-P1-03: banUser/unbanUser token/cache/Redis revocation + JwtStrategy + login/refresh
 * - AUD-P0-03 & AUD-P1-02: AdminResolver/ContentResolver RBAC guards + CatalogResolver (Contract 2.1)
 * - AUD-P0-04: Michelangelo maxHandSize=3 discardToLimit softlock fix
 * - AUD-P0-05: Friendly-fire / self-attack rejection (FRIENDLY_FIRE)
 * - AUD-P0-06: joinGame race guard, VS_AI rejection, MAX_ACTIVE_GAMES limit
 * - AUD-P0-08: refreshTokens concurrent rotation race & family revocation
 * - AUD-P1-05 (Contract 2.2): formatGraphqlError canonical codes, ruleCode, log redaction + BOOST_NO_VALUE
 * - AUD-P1-08: executeToggleDoor adjacency/owner/action validation & action consumption
 */
import 'reflect-metadata';
import {
  BadRequestException,
  ConflictException,
  ForbiddenException,
  UnauthorizedException,
} from '@nestjs/common';
import { GUARDS_METADATA } from '@nestjs/common/constants';
import { GameMode, GameStatus } from '@prisma/client';
import * as bcrypt from 'bcrypt';
import { AuthResolver } from './auth/auth.resolver';
import { AuthService } from './auth/auth.service';
import { GqlAuthGuard } from './auth/guards/gql-auth.guard';
import { JwtStrategy } from './auth/strategies/jwt.strategy';
import { IS_PUBLIC_KEY } from './common/decorators';
import { AdminResolver } from './admin/admin.resolver';
import { AdminService } from './admin/admin.service';
import { AdminGuard, ModeratorGuard } from './admin/guards/admin.guard';
import { ContentResolver } from './content/content.resolver';
import { CatalogResolver } from './content/catalog.resolver';
import { formatGraphqlError } from './graphql/graphql.module';
import { GameService } from './games/game.service';
import { MaxActiveGamesException } from './games/exceptions/game.exceptions';
import { s03Card, s03Engine, s03Fixture } from './test/fixtures/s03-engine.fixture';
import { CardType, FighterType, GamePhase } from './game-engine/models';
import { GameRulesValidator } from './game-engine/validators/game-rules.validator';
import { AdjacencyService } from './game-engine/engine/adjacency.service';

jest.mock('bcrypt');
const mockedBcrypt = bcrypt as jest.Mocked<typeof bcrypt>;

function getMethodGuards(target: object, method: string): unknown[] {
  const fn = (target as Record<string, unknown>)[method];
  const methodGuards = (fn ? Reflect.getMetadata(GUARDS_METADATA, fn as object) : undefined) ?? [];
  const classGuards = Reflect.getMetadata(GUARDS_METADATA, target.constructor) ?? [];
  return [...classGuards, ...methodGuards];
}

describe('Audit Remediation Regressions (AUD-P0 / AUD-P1)', () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  describe('AUD-P0-01: logout authentication & non-global revocation', () => {
    it('guards AuthResolver.logout with GqlAuthGuard', () => {
      const guards = getMethodGuards(AuthResolver.prototype, 'logout');
      expect(guards).toContain(GqlAuthGuard);
    });

    it('refuses logout with missing/empty userId without touching refreshToken.updateMany', async () => {
      const prisma: any = {
        refreshToken: { updateMany: jest.fn() },
        authAuditLog: { create: jest.fn() },
      };
      const jwt: any = { decode: jest.fn() };
      const config: any = { get: jest.fn() };
      const redis: any = { addToBlacklist: jest.fn(), invalidateUserCache: jest.fn() };

      const service = new AuthService(prisma, jwt, config, redis);

      await expect(service.logout(undefined as any, 'tok')).rejects.toBeInstanceOf(
        UnauthorizedException,
      );
      await expect(service.logout('   ', 'tok')).rejects.toBeInstanceOf(UnauthorizedException);
      expect(prisma.refreshToken.updateMany).not.toHaveBeenCalled();
    });

    it('blacklists both raw access token and jti on valid logout', async () => {
      const prisma: any = {
        refreshToken: { updateMany: jest.fn().mockResolvedValue({ count: 2 }) },
        authAuditLog: { create: jest.fn().mockResolvedValue({}) },
      };
      const jwt: any = {
        decode: jest.fn().mockReturnValue({
          exp: Math.floor(Date.now() / 1000) + 600,
          jti: 'jti-abc-123',
        }),
      };
      const config: any = { get: jest.fn() };
      const redis: any = {
        addToBlacklist: jest.fn().mockResolvedValue(undefined),
        invalidateUserCache: jest.fn().mockResolvedValue(undefined),
      };

      const service = new AuthService(prisma, jwt, config, redis);
      await service.logout('user-1', 'raw-jwt-token');

      expect(redis.addToBlacklist).toHaveBeenCalledWith('raw-jwt-token', expect.any(Number));
      expect(redis.addToBlacklist).toHaveBeenCalledWith('jti:jti-abc-123', expect.any(Number));
      expect(prisma.refreshToken.updateMany).toHaveBeenCalledWith({
        where: { userId: 'user-1', revokedAt: null },
        data: { revokedAt: expect.any(Date) },
      });
    });
  });

  describe('AUD-P0-02 & AUD-P1-03: banUser/unbanUser enforcement & raw cache key', () => {
    it('banUser atomically revokes refresh tokens, invalidates cache, and records Redis ban', async () => {
      const tx = {
        user: { update: jest.fn().mockResolvedValue({}) },
        refreshToken: { updateMany: jest.fn().mockResolvedValue({ count: 3 }) },
      };
      const prisma: any = {
        user: { findUnique: jest.fn().mockResolvedValue({ id: 'u-ban', deletedAt: null }) },
        $transaction: jest.fn(async (cb: (client: typeof tx) => unknown) => cb(tx)),
      };
      const redis: any = {
        invalidateUserCache: jest.fn().mockResolvedValue(undefined),
        setUserBanned: jest.fn().mockResolvedValue(undefined),
        clearUserBanned: jest.fn().mockResolvedValue(undefined),
      };

      const adminService = new AdminService(prisma, {} as any, redis);
      await expect(adminService.banUser('u-ban')).resolves.toBe(true);

      expect(tx.user.update).toHaveBeenCalledWith({
        where: { id: 'u-ban' },
        data: { deletedAt: expect.any(Date) },
      });
      expect(tx.refreshToken.updateMany).toHaveBeenCalledWith({
        where: { userId: 'u-ban', revokedAt: null },
        data: { revokedAt: expect.any(Date) },
      });
      expect(redis.invalidateUserCache).toHaveBeenCalledWith('u-ban');
      expect(redis.setUserBanned).toHaveBeenCalledWith('u-ban', expect.any(Number));

      prisma.user.update = jest.fn().mockResolvedValue({});
      await expect(adminService.unbanUser('u-ban')).resolves.toBe(true);
      expect(redis.clearUserBanned).toHaveBeenCalledWith('u-ban');
    });

    it('JwtStrategy rejects banned users via Redis immediately and looks up raw sub in cache', async () => {
      const prisma: any = {
        user: {
          findUnique: jest.fn().mockResolvedValue({
            id: 'u-ok',
            email: 'ok@test.local',
            username: 'ok',
            avatar: null,
            role: 'USER',
            createdAt: new Date(),
            emailVerified: new Date(),
            deletedAt: null,
          }),
        },
      };
      const redis: any = {
        isBlacklisted: jest.fn().mockResolvedValue(false),
        getUserBannedAt: jest.fn().mockResolvedValueOnce(Date.now()).mockResolvedValueOnce(null),
        getUserFromCache: jest.fn().mockResolvedValue(null),
        cacheUser: jest.fn().mockResolvedValue(undefined),
      };
      const config: any = { get: jest.fn().mockReturnValue('test-jwt-secret') };

      const strategy = new JwtStrategy(prisma, redis, config);
      const req = { headers: { authorization: 'Bearer some-token' } };

      await expect(strategy.validate(req, { sub: 'u-banned', jti: 'j1' })).rejects.toBeInstanceOf(
        ForbiddenException,
      );
      expect(prisma.user.findUnique).not.toHaveBeenCalled();

      const okUser = await strategy.validate(req, { sub: 'u-ok', jti: 'j2' });
      expect(okUser.id).toBe('u-ok');
      // AUD-P1-03: raw payload.sub without double "user:" prefix
      expect(redis.getUserFromCache).toHaveBeenCalledWith('u-ok');
    });

    it('AuthService.login rejects banned users (deletedAt !== null)', async () => {
      const prisma: any = {
        user: {
          findUnique: jest.fn().mockResolvedValue({
            id: 'u-banned',
            email: 'banned@test.local',
            username: 'banned',
            password: 'hash',
            deletedAt: new Date(),
          }),
        },
        authAuditLog: { create: jest.fn().mockResolvedValue({}) },
      };
      mockedBcrypt.compare.mockResolvedValue(true as never);
      const service = new AuthService(prisma, {} as any, {} as any, {} as any);

      await expect(
        service.login({ email: 'banned@test.local', password: 'password123' }),
      ).rejects.toBeInstanceOf(ForbiddenException);
    });
  });

  describe('AUD-P0-03 & AUD-P1-02: AdminResolver RBAC, ContentResolver & CatalogResolver (Contract 2.1)', () => {
    it('enforces AdminGuard on PII/stats/mutations and ModeratorGuard on operational queries', () => {
      for (const method of ['getStats', 'getUser', 'getUsersList', 'getUserList', 'banUser', 'createHero']) {
        const guards = getMethodGuards(AdminResolver.prototype, method);
        expect(guards).toContain(GqlAuthGuard);
        expect(guards).toContain(AdminGuard);
      }
      for (const method of [
        'getGamesList',
        'getGameList',
        'getGame',
        'getMatchmakingQueue',
        'getAuditLogs',
        'getHeroesList',
        'getHeroList',
        'getBoardsList',
        'getBoardList',
        'getCardsList',
        'getCardList',
      ]) {
        const guards = getMethodGuards(AdminResolver.prototype, method);
        expect(guards).toContain(GqlAuthGuard);
        expect(guards).toContain(ModeratorGuard);
      }

      // clearContentCache (clearCache) must NOT be @Public() and MUST require AdminGuard
      const isPublic = Reflect.getMetadata(IS_PUBLIC_KEY, ContentResolver.prototype.clearCache);
      expect(isPublic).toBeFalsy();
      expect(getMethodGuards(ContentResolver.prototype, 'clearCache')).toContain(AdminGuard);
    });

    it('CatalogResolver is guarded by GqlAuthGuard, clamps limits 1..200, and returns Contract 2.1 shape', async () => {
      expect(Reflect.getMetadata(GUARDS_METADATA, CatalogResolver)).toContain(GqlAuthGuard);

      const prisma: any = {
        board: {
          findMany: jest.fn().mockResolvedValue([
            {
              id: 'c121b47f8d6eb28daccb76d05',
              name: 'Marmoreal · original map',
              nameEn: 'Marmoreal',
              nameRu: 'Мармореаль',
              cells: [{ x: 0, y: 0, links: [{ x: 1, y: 0 }] }],
            },
          ]),
          count: jest.fn().mockResolvedValue(1),
        },
        hero: {
          findMany: jest.fn().mockResolvedValue([
            {
              id: 'c-hero-1',
              name: 'Medusa',
              nameEn: 'Medusa',
              nameRu: 'Медуза',
              health: 16,
              movement: 3,
              ability: { name: 'Gaze' },
              properties: { attackType: 'range' },
              sidekicks: [{ name: 'Harpies', count: 3 }],
            },
          ]),
          count: jest.fn().mockResolvedValue(1),
        },
      };
      const redis: any = { getJson: jest.fn().mockResolvedValue(null), setJsonex: jest.fn() };
      const contentDb: any = {
        isCacheDisabled: jest.fn().mockReturnValue(true),
        getCatalogCacheEpoch: jest.fn().mockResolvedValue(1),
      };

      const resolver = new CatalogResolver(prisma, redis, contentDb);
      const boards = await resolver.catalogBoards(9999);
      expect(prisma.board.findMany).toHaveBeenCalledWith(expect.objectContaining({ take: 200 }));
      expect(boards).toEqual({
        total: 1,
        items: [
          {
            id: 'c121b47f8d6eb28daccb76d05',
            name: 'Marmoreal · original map',
            nameEn: 'Marmoreal',
            nameRu: 'Мармореаль',
            hasTopology: true,
            set: 'battle-of-legends-volume-one',
            maxPlayers: 4,
            wave: 'wave-1',
            trayPreset: 'T2',
            mechanicsSummary: 'standard',
            isCoop: false,
          },
        ],
      });

      const heroes = await resolver.catalogHeroes(0);
      expect(prisma.hero.findMany).toHaveBeenCalledWith(expect.objectContaining({ take: 1 }));
      expect(heroes.items[0]).toMatchObject({
        id: 'c-hero-1',
        movement: 3,
        ability: JSON.stringify({ name: 'Gaze' }),
        properties: JSON.stringify({ attackType: 'range' }),
        sidekicks: JSON.stringify([{ name: 'Harpies', count: 3 }]),
      });
    });
  });

  describe('AUD-P0-04: Michelangelo maxHandSize=3 discardToLimit softlock fix', () => {
    it('allows Michelangelo to discard down from 4 to 3 cards and advances the turn', async () => {
      const { executor } = s03Engine({ abilities: true });
      const base = s03Fixture(4, 0);
      const state = {
        ...base,
        phase: GamePhase.TURN_END,
        players: base.players.map((p) =>
          p.userId === 'a' ? { ...p, heroId: 'michelangelo' } : p,
        ),
        fighters: base.fighters.map((f) =>
          f.id === 'a' ? { ...f, heroId: 'michelangelo', name: 'Michelangelo' } : f,
        ),
        metadata: {
          ...base.metadata,
          actionsRemaining: 0,
          pendingHandDiscard: { id: 'phd-1', playerId: 'a', count: 1 },
        },
      };

      const res = await executor.executeDiscardToLimit(
        { gameId: state.gameId, pendingId: 'phd-1', cardIds: ['h0'] },
        { gameId: state.gameId, userId: 'a', currentState: state },
      );

      expect(res.success).toBe(true);
      expect(res.gameState!.handZones.a.cards).toHaveLength(3);
      expect(res.gameState!.metadata.pendingHandDiscard).toBeUndefined();
      expect(res.gameState!.currentTurnPlayerId).toBe('b');
    });
  });

  describe('AUD-P0-05: Friendly-fire and self-attack rejection (FRIENDLY_FIRE)', () => {
    it('rejects self-attack and attacking own sidekick in validator and executor', async () => {
      const validator = new GameRulesValidator(new AdjacencyService());
      const { executor } = s03Engine();
      const base = s03Fixture(1, 2);
      const state = {
        ...base,
        fighters: base.fighters.map((f) =>
          f.id === 'a' ? { ...f, attackType: 'ranged' as const } : f,
        ),
        boardState: {
          ...base.boardState,
          cells: base.boardState.cells.map((row) => row.map((c) => ({ ...c, zones: ['red'] }))),
        },
      };

      const selfVal = validator.validateAttackWithParams(state, 'a', 'a', 'h0', 'a');
      expect(selfVal.valid).toBe(false);
      expect(selfVal.code).toBe('FRIENDLY_FIRE');

      const allyVal = validator.validateAttackWithParams(state, 'a', 'helper', 'h0', 'a');
      expect(allyVal.valid).toBe(false);
      expect(allyVal.code).toBe('FRIENDLY_FIRE');

      const selfExec = await executor.executeAttack(
        { gameId: state.gameId, attackerId: 'a', targetId: 'a', cardId: 'h0' },
        { gameId: state.gameId, userId: 'a', currentState: state },
      );
      expect(selfExec.success).toBe(false);
      expect(selfExec.code).toBe('FRIENDLY_FIRE');

      const allyExec = await executor.executeAttack(
        { gameId: state.gameId, attackerId: 'a', targetId: 'helper', cardId: 'h0' },
        { gameId: state.gameId, userId: 'a', currentState: state },
      );
      expect(allyExec.success).toBe(false);
      expect(allyExec.code).toBe('FRIENDLY_FIRE');
    });
  });

  describe('AUD-P0-06: joinGame concurrency race, VS_AI block, and MAX_ACTIVE_GAMES', () => {
    it('throws ConflictException and does not create a 3rd GamePlayer if atomic claim returns count=0', async () => {
      const tx = {
        $queryRaw: jest.fn().mockResolvedValue([]),
        game: {
          findUnique: jest.fn().mockResolvedValue({
            id: 'g1',
            status: GameStatus.LOBBY,
            mode: GameMode.ONE_V_ONE,
            hostId: 'host',
            opponentId: null,
            players: [{ userId: 'host', heroId: 'hero-1' }],
          }),
          updateMany: jest.fn().mockResolvedValue({ count: 0 }),
        },
        gamePlayer: { create: jest.fn() },
      };
      const prisma: any = {
        game: { count: jest.fn().mockResolvedValue(0) },
        $transaction: jest.fn(async (cb: (client: typeof tx) => unknown) => cb(tx)),
      };
      const service = new GameService(prisma, {} as any, {} as any, {} as any, {} as any);

      await expect(service.joinGame('g1', 'late-joiner')).rejects.toBeInstanceOf(ConflictException);
      expect(tx.gamePlayer.create).not.toHaveBeenCalled();
    });

    it('rejects joining a VS_AI game and enforces MAX_ACTIVE_GAMES', async () => {
      const txVsAi = {
        $queryRaw: jest.fn().mockResolvedValue([]),
        game: {
          findUnique: jest.fn().mockResolvedValue({
            id: 'g-ai',
            status: GameStatus.LOBBY,
            mode: GameMode.VS_AI,
            hostId: 'host',
            opponentId: null,
            players: [],
          }),
        },
      };
      const prisma: any = {
        game: { count: jest.fn().mockResolvedValueOnce(0).mockResolvedValueOnce(10) },
        $transaction: jest.fn(async (cb: (client: typeof txVsAi) => unknown) => cb(txVsAi)),
      };
      const service = new GameService(prisma, {} as any, {} as any, {} as any, {} as any);

      await expect(service.joinGame('g-ai', 'human2')).rejects.toBeInstanceOf(BadRequestException);
      await expect(service.joinGame('g-any', 'spammer')).rejects.toBeInstanceOf(
        MaxActiveGamesException,
      );
    });
  });

  describe('AUD-P0-08: refreshTokens concurrent rotation race revokes entire token family', () => {
    it('commits family revocation inside $transaction before throwing UnauthorizedException', async () => {
      const user = { id: 'u1', email: 'u1@test.local', username: 'u1', deletedAt: null };
      let txCommitted = false;
      const tx = {
        refreshToken: {
          updateMany: jest.fn().mockResolvedValueOnce({ count: 0 }).mockResolvedValueOnce({ count: 2 }),
          create: jest.fn(),
          update: jest.fn(),
        },
      };
      const prisma: any = {
        refreshToken: {
          findMany: jest.fn().mockResolvedValue([
            {
              id: 'rt-1',
              token: 'hashed',
              userId: 'u1',
              expiresAt: new Date(Date.now() + 60_000),
              revokedAt: null,
              user,
            },
          ]),
        },
        $transaction: jest.fn(async (cb: (client: typeof tx) => Promise<unknown>) => {
          const result = await cb(tx);
          // Only mark committed if callback returns normally (matches Postgres rollback-on-throw)
          txCommitted = true;
          return result;
        }),
      };
      const jwt: any = {
        verifyAsync: jest.fn().mockResolvedValue({ sub: 'u1', email: 'u1@test.local' }),
        signAsync: jest.fn().mockResolvedValue('new-tok'),
      };
      const config: any = {
        get: jest.fn((key: string) =>
          key === 'jwt.refreshSecret' ? 'refresh-secret' : key === 'jwt.secret' ? 'access-secret' : '15m',
        ),
      };
      const redis: any = { invalidateUserCache: jest.fn().mockResolvedValue(undefined) };

      mockedBcrypt.compare.mockResolvedValue(true as never);
      mockedBcrypt.hash.mockResolvedValue('hashed-new' as never);

      const service = new AuthService(prisma, jwt, config, redis);

      await expect(service.refreshTokens('incoming-refresh')).rejects.toBeInstanceOf(
        UnauthorizedException,
      );
      expect(txCommitted).toBe(true);
      expect(tx.refreshToken.updateMany).toHaveBeenNthCalledWith(1, {
        where: { id: 'rt-1', revokedAt: null },
        data: { revokedAt: expect.any(Date) },
      });
      expect(tx.refreshToken.updateMany).toHaveBeenNthCalledWith(2, {
        where: { userId: 'u1', revokedAt: null },
        data: { revokedAt: expect.any(Date) },
      });
      expect(tx.refreshToken.create).not.toHaveBeenCalled();
    });
  });

  describe('AUD-P1-05 (Contract 2.2): formatGraphqlError canonical codes & redaction', () => {
    const prevEnv = process.env.NODE_ENV;
    afterEach(() => {
      process.env.NODE_ENV = prevEnv;
    });

    it('maps HTTP statuses to canonical codes in production and redacts secrets from logs', () => {
      process.env.NODE_ENV = 'production';
      const spy = jest.spyOn(console, 'error').mockImplementation(() => {});

      const notFound = formatGraphqlError({
        message: 'Игра не найдена',
        extensions: { originalError: { statusCode: 404 } },
      });
      expect(notFound.extensions).toEqual({ code: 'NOT_FOUND' });
      expect(notFound.message).toBe('Игра не найдена');

      const throttled = formatGraphqlError({
        message: 'ThrottlerException: Too Many Requests',
        extensions: { originalError: { statusCode: 429 } },
      });
      expect(throttled.extensions).toEqual({ code: 'TOO_MANY_REQUESTS' });

      const forbidden = formatGraphqlError({
        message: 'Forbidden resource',
        extensions: { originalError: { statusCode: 403 } },
      });
      expect(forbidden.extensions).toEqual({ code: 'FORBIDDEN' });

      const prose = formatGraphqlError({
        message: 'Invalid code provided',
        extensions: { originalError: { statusCode: 400 } },
      });
      expect(prose.message).toBe('Invalid code provided');
      expect(prose.extensions).toEqual({ code: 'BAD_REQUEST' });

      const secretLeak = formatGraphqlError({
        message: 'Auth failed Bearer eyJhbGciOiJIUzI1NiJ9.payload.sig code: ABC123',
        extensions: { originalError: { statusCode: 500 } },
      });
      expect(secretLeak.message).toBe('Internal server error');
      expect(secretLeak.extensions).toEqual({ code: 'INTERNAL_SERVER_ERROR' });
      const loggedPayload = JSON.stringify(spy.mock.calls[spy.mock.calls.length - 1]);
      expect(loggedPayload).not.toContain('eyJhbGciOiJIUzI1NiJ9');
      expect(loggedPayload).not.toContain('ABC123');

      spy.mockRestore();
    });
  });

  describe('AUD-P1-08: executeToggleDoor adjacency/owner/action enforcement', () => {
    it('rejects toggleDoor without adjacent own fighter or actions, and consumes 1 action when valid', async () => {
      const { executor } = s03Engine();
      const base = s03Fixture(1, 2);
      const stateWithDoor = {
        ...base,
        boardState: {
          ...base.boardState,
          doors: { '1:0': false, '5:0': false },
        },
      };

      // Far door (5,0) — no owned living fighter adjacent
      const tooFar = await executor.executeToggleDoor(
        { gameId: base.gameId, x: 5, y: 0 },
        { gameId: base.gameId, userId: 'a', currentState: stateWithDoor },
      );
      expect(tooFar.success).toBe(false);

      // Adjacent door (1,0) but 0 actions remaining
      const noActions = await executor.executeToggleDoor(
        { gameId: base.gameId, x: 1, y: 0 },
        {
          gameId: base.gameId,
          userId: 'a',
          currentState: {
            ...stateWithDoor,
            metadata: { ...stateWithDoor.metadata, actionsRemaining: 0 },
          },
        },
      );
      expect(noActions.success).toBe(false);

      // Valid toggle: fighter 'a' at (0,0) is adjacent to door (1,0) with 2 actions
      const ok = await executor.executeToggleDoor(
        { gameId: base.gameId, x: 1, y: 0 },
        { gameId: base.gameId, userId: 'a', currentState: stateWithDoor },
      );
      expect(ok.success).toBe(true);
      expect(ok.gameState!.boardState.doors!['1:0']).toBe(true);
      expect(ok.gameState!.metadata.actionsRemaining).toBe(1);
      expect(ok.gameState!.sequenceNumber).toBe(stateWithDoor.sequenceNumber + 1);
    });

    it('rejects Loki Trick card as maneuver boost with BOOST_NO_VALUE', async () => {
      const { executor } = s03Engine();
      const base = s03Fixture(0, 2);
      const trickCard = {
        ...s03Card('trick-1'),
        name: 'Trick: The Trickster',
        nameEn: 'Trick: The Trickster',
        cardType: CardType.SCHEME,
        boostValue: 2,
        isVisible: true,
      };
      const state = {
        ...base,
        handZones: {
          ...base.handZones,
          a: { cards: [trickCard], maxSize: 7 },
        },
        metadata: {
          ...base.metadata,
          pendingManeuver: { id: 'm1', playerId: 'a' },
        },
      };

      const res = await executor.executeManeuver(
        {
          gameId: state.gameId,
          maneuverId: 'm1',
          moves: [{ fighterId: 'a', path: [{ x: 1, y: 0 }] }],
          boostCardId: 'trick-1',
        },
        { gameId: state.gameId, userId: 'a', currentState: state },
      );

      expect(res.success).toBe(false);
      expect(res.code).toBe('BOOST_NO_VALUE');
    });
  });
});
