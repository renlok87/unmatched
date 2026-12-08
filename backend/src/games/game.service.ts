import {
  Injectable,
  Logger,
  NotFoundException,
  BadRequestException,
  Optional,
  Inject,
  forwardRef,
} from '@nestjs/common';
import { PrismaService } from '../database/prisma.service';
import { RedisService } from '../redis/redis.service';
import { GameInitializationService } from './services/game-initialization.service';
import { GameActionService } from './services/game-action.service';
import { GameSubscriptionService } from './game-subscription.service';
import { GameStateService } from './game-state.service';
import { AiTurnService } from './services/ai-turn.service';
import { CombatTimeoutService } from './services/combat-timeout.service';
import { GameActionType } from './models/game-action.model';
import { GameStatus, GameMode } from './dto';
import { GameResponse } from './models';
import { GameAccessDeniedException, MaxActiveGamesException } from './exceptions/game.exceptions';
import {
  DEFAULT_BOARD_ID,
  DEFAULT_BOARD_NAME,
  hasApprovedBoardTopology,
  isSohoTestBoardDisabled,
} from './default-board';
import {
  GAME_FULL_INCLUDE,
  generateUniqueGameCode,
  mapToGameResponse,
} from './lobby/game-response.mapper';
import { GameLobbyHelper, type GameLobbyHost } from './lobby/game-lobby.helper';
import { GameLifecycleHelper, type GameLifecycleHost } from './lobby/game-lifecycle.helper';

/* eslint-disable @typescript-eslint/no-unsafe-assignment */
/* eslint-disable @typescript-eslint/no-unsafe-member-access */
/* eslint-disable @typescript-eslint/no-unsafe-call */
/* eslint-disable @typescript-eslint/no-unused-vars */
/* eslint-disable @typescript-eslint/no-unsafe-enum-comparison */

@Injectable()
export class GameService {
  private readonly logger = new Logger(GameService.name);
  private readonly CACHE_TTL = 300;
  private readonly GAME_CACHE_PREFIX = 'game:';
  private readonly GAMES_LIST_CACHE_PREFIX = 'games:list:';
  private readonly MAX_ACTIVE_GAMES = 5;
  private readonly AI_USER_EMAIL = 'ai@unmached.local';
  /** VS_AI: герои, за которых играет бот, по порядку предпочтения — ростер UE-клиента (ВР-02). */
  static readonly AI_HERO_ROSTER: readonly string[] = ['King Arthur', 'Medusa'];
  private availableGamesEpoch = 1;

  constructor(
    private prisma: PrismaService,
    private redis: RedisService,
    private gameInitialization: GameInitializationService,
    private gameActionService: GameActionService,
    private gameSubscriptionService: GameSubscriptionService,
    @Optional() private readonly aiTurnService?: AiTurnService,
    @Optional()
    @Inject(forwardRef(() => CombatTimeoutService))
    private readonly combatTimeoutService?: CombatTimeoutService,
    @Optional() private readonly gameStateService?: GameStateService,
  ) {}

  private get lobby(): GameLobbyHelper {
    const host: GameLobbyHost = {
      prisma: this.prisma,
      logger: this.logger,
      gameStateService: this.gameStateService,
      maxActiveGames: this.MAX_ACTIVE_GAMES,
      getGame: (id, bypass) => this.getGame(id, bypass),
      validateHeroId: (heroId) => this.validateHeroId(heroId),
      abortGame: (id, uid, reason) => this.abortGame(id, uid, reason),
      publishLobby: (id, type, payload) => this.publishLobby(id, type, payload),
      recordLobbyAction: (id, pid, type, seq, meta) => this.recordLobbyAction(id, pid, type, seq, meta),
      invalidateGameCache: (id) => this.invalidateGameCache(id),
      invalidateGamesListForBoth: (h, o) => this.invalidateGamesListForBoth(h, o),
      invalidateAvailableGamesCache: () => this.invalidateAvailableGamesCache(),
    };
    return new GameLobbyHelper(host);
  }

  private get lifecycle(): GameLifecycleHelper {
    const host: GameLifecycleHost = {
      prisma: this.prisma,
      redis: this.redis,
      logger: this.logger,
      gameInitialization: this.gameInitialization,
      aiTurnService: this.aiTurnService,
      combatTimeoutService: this.combatTimeoutService,
      gameStateService: this.gameStateService,
      aiUserEmail: this.AI_USER_EMAIL,
      aiHeroRoster: GameService.AI_HERO_ROSTER,
      getGame: (id, bypass) => this.getGame(id, bypass),
      publishLobby: (id, type, payload) => this.publishLobby(id, type, payload),
      recordLobbyAction: (id, pid, type, seq, meta) => this.recordLobbyAction(id, pid, type, seq, meta),
      invalidateGameCache: (id) => this.invalidateGameCache(id),
      invalidateGamesListForBoth: (h, o) => this.invalidateGamesListForBoth(h, o),
      invalidateAvailableGamesCache: () => this.invalidateAvailableGamesCache(),
    };
    return new GameLifecycleHelper(host);
  }

  private async publishLobby(
    gameId: string,
    eventType: string,
    payload: Record<string, unknown>,
  ): Promise<void> {
    try {
      await this.gameSubscriptionService.publishLobbyEvent(gameId, eventType, payload);
    } catch (e) {
      this.logger.warn(`Failed to publish lobby event ${eventType} for game ${gameId}: ${e}`);
    }
  }

  private async recordLobbyAction(
    gameId: string,
    playerId: string,
    type: GameActionType,
    sequenceNumber: number,
    metadata: Record<string, unknown> = {},
  ): Promise<void> {
    try {
      await this.gameActionService.recordAction({
        gameId,
        sequenceNumber,
        type,
        playerId,
        metadata,
      });
    } catch (e) {
      this.logger.warn(`Failed to record lobby action ${type} for game ${gameId}: ${e}`);
    }
  }

  async createGame(
    dto: { mode?: GameMode; boardId?: string },
    userId: string,
    idempotencyKey?: string,
  ): Promise<GameResponse> {
    if (idempotencyKey) {
      const existingGame = await this.findGameByIdempotencyKey(idempotencyKey, userId);
      if (existingGame) {
        return await this.getGame(existingGame.id);
      }
    }

    const boardId = dto.boardId || DEFAULT_BOARD_ID;
    if (isSohoTestBoardDisabled(boardId)) {
      throw new BadRequestException('Доска доступна только в художественном превью');
    }

    const activeGamesCount = await this.prisma.game.count({
      where: {
        OR: [{ hostId: userId }, { opponentId: userId }],
        status: { in: [GameStatus.PENDING, GameStatus.LOBBY, GameStatus.IN_PROGRESS] },
      },
    });
    if (activeGamesCount >= this.MAX_ACTIVE_GAMES) {
      throw new MaxActiveGamesException(activeGamesCount, this.MAX_ACTIVE_GAMES);
    }

    const board = await this.prisma.board.findUnique({
      where: { id: boardId },
      select: { id: true, features: true },
    });
    if (!board) {
      throw new BadRequestException(
        dto.boardId
          ? `Доска ${boardId} не найдена`
          : `Доска по умолчанию «${DEFAULT_BOARD_NAME}» (${DEFAULT_BOARD_ID}) отсутствует в БД: ` +
            'засейте её prisma/seed-env-map-boards.ts',
      );
    }
    if (!hasApprovedBoardTopology(boardId, board.features)) {
      throw new BadRequestException('На сервере отсутствует утверждённая раскладка этой доски');
    }

    const code = await this.generateGameCode();

    const game = await this.prisma.$transaction(async (tx) => {
      const newGame = await tx.game.create({
        data: {
          hostId: userId,
          boardId,
          mode: dto.mode || GameMode.ONE_V_ONE,
          status: GameStatus.LOBBY,
          code,
          ...(idempotencyKey && { idempotencyKey }),
        },
      });

      await tx.gamePlayer.create({
        data: { gameId: newGame.id, userId, seatOrder: 0 },
      });

      return newGame;
    });

    await this.invalidateGamesListCache(userId);
    await this.invalidateAvailableGamesCache();

    await this.recordLobbyAction(game.id, userId, GameActionType.GAME_CREATED, 0, {
      mode: dto.mode || GameMode.ONE_V_ONE,
      boardId,
    });

    return await this.getGame(game.id);
  }

  async getGameByCode(code: string): Promise<GameResponse | null> {
    const game = await this.prisma.game.findUnique({
      where: { code },
      include: GAME_FULL_INCLUDE,
    });

    if (!game || game.status !== GameStatus.LOBBY || game.opponentId) {
      return null;
    }
    return mapToGameResponse(game);
  }

  private async findGameByIdempotencyKey(
    idempotencyKey: string,
    userId: string,
  ): Promise<{ id: string } | null> {
    return await this.prisma.game.findFirst({
      where: { idempotencyKey, hostId: userId },
      select: { id: true },
    });
  }

  async getGame(gameId: string, bypassCache = false): Promise<GameResponse> {
    const cacheKey = `${this.GAME_CACHE_PREFIX}${gameId}`;
    const cached = bypassCache ? null : await this.redis.getJson<GameResponse>(cacheKey);
    if (cached) {
      if (cached.status === GameStatus.FINISHED || cached.status === GameStatus.ABORTED) {
        return cached;
      }
      const row = await this.prisma.game.findUnique({
        where: { id: gameId },
        select: { status: true, version: true },
      });
      if (!row) {
        throw new NotFoundException('Игра не найдена');
      }
      if (row.status === cached.status && row.version === cached.version) {
        return cached;
      }
    }

    const game = await this.prisma.game.findUnique({
      where: { id: gameId },
      include: GAME_FULL_INCLUDE,
    });

    if (!game) {
      throw new NotFoundException('Игра не найдена');
    }

    const response = mapToGameResponse(game);

    try {
      await this.redis.setJsonex(cacheKey, this.CACHE_TTL, response);
    } catch (error) {
      this.logger.warn(`Game cache write failed for ${gameId}: ${error}`);
    }

    return response;
  }

  async checkGameAccess(gameId: string, userId: string): Promise<void> {
    const game = await this.prisma.game.findUnique({
      where: { id: gameId },
      select: { hostId: true, opponentId: true, status: true },
    });

    if (!game) {
      throw new NotFoundException('Игра не найдена');
    }

    if (game.status === GameStatus.FINISHED || game.status === GameStatus.ABORTED) {
      return;
    }

    if (game.hostId !== userId && game.opponentId !== userId) {
      throw new GameAccessDeniedException(gameId);
    }
  }

  async requireParticipation(gameId: string, userId: string): Promise<void> {
    const player = await this.prisma.gamePlayer.findUnique({
      where: { gameId_userId: { gameId, userId } },
    });

    if (!player) {
      throw new GameAccessDeniedException(gameId);
    }
  }

  async validateHeroId(heroId: string): Promise<void> {
    if (!heroId) {
      throw new BadRequestException('Hero ID обязателен');
    }

    const hero = await this.prisma.hero.findUnique({
      where: { id: heroId },
      select: {
        id: true,
        name: true,
        _count: { select: { cards: true } },
      },
    });
    if (!hero) {
      throw new NotFoundException('Герой не найден');
    }

    const cardCount = hero._count?.cards;
    const rawCards = (hero as unknown as { cards?: unknown[] }).cards;
    if (
      (typeof cardCount === 'number' && cardCount === 0) ||
      (cardCount === undefined && Array.isArray(rawCards) && rawCards.length === 0)
    ) {
      throw new BadRequestException(
        `Герой «${hero.name}» недоступен для игры (нет карт в колоде)`,
      );
    }
  }

  async myGames(
    userId: string,
    filters?: { status?: GameStatus; limit?: number },
  ): Promise<GameResponse[]> {
    const games = await this.prisma.game.findMany({
      where: {
        OR: [{ hostId: userId }, { opponentId: userId }],
        ...(filters?.status && { status: filters.status }),
      },
      include: GAME_FULL_INCLUDE,
      orderBy: { updatedAt: 'desc' },
      take: filters?.limit || 50,
    });

    return games.map((g) => mapToGameResponse(g));
  }

  async availableGames(filters?: { mode?: GameMode; limit?: number }): Promise<GameResponse[]> {
    if (filters?.mode === GameMode.VS_AI) {
      return [];
    }

    const limit = Number.isFinite(filters?.limit)
      ? Math.min(50, Math.max(1, Math.trunc(filters!.limit!)))
      : 20;
    const modeKey = filters?.mode || 'all';
    const epochRaw =
      typeof (this.redis as any)?.get === 'function'
        ? await this.redis.get('games:available:epoch').catch(() => null)
        : null;
    const epoch = epochRaw || String(this.availableGamesEpoch);
    const cacheKey = `games:available:v${epoch}:${modeKey}:${limit}`;
    const cached = await this.redis.getJson<GameResponse[]>(cacheKey);
    if (cached) {
      return cached;
    }

    const games = await this.prisma.game.findMany({
      where: {
        status: GameStatus.LOBBY,
        opponentId: null,
        mode: filters?.mode ?? { not: GameMode.VS_AI },
      },
      include: GAME_FULL_INCLUDE,
      orderBy: { createdAt: 'desc' },
      take: limit,
    });

    const response = games.map((g) => ({ ...mapToGameResponse(g), code: null }));
    await this.redis.setJsonex(cacheKey, 30, response);
    return response;
  }

  async joinGame(gameId: string, userId: string, heroId?: string): Promise<GameResponse> {
    if (heroId) {
      await this.validateHeroId(heroId);
    }
    return this.lobby.joinGame(gameId, userId, heroId);
  }

  async leaveGame(gameId: string, userId: string): Promise<void> {
    return this.lobby.leaveGame(gameId, userId);
  }

  async startGame(gameId: string, userId: string): Promise<GameResponse> {
    return this.lifecycle.startGame(gameId, userId);
  }

  async abortGame(gameId: string, userId: string, reason = 'aborted'): Promise<GameResponse> {
    return this.lifecycle.abortGame(gameId, userId, reason);
  }

  async toggleReady(gameId: string, userId: string): Promise<GameResponse> {
    return this.lobby.toggleReady(gameId, userId);
  }

  async selectBoard(gameId: string, userId: string, boardId: string): Promise<GameResponse> {
    return this.lobby.selectBoard(gameId, userId, boardId);
  }

  async selectHero(gameId: string, userId: string, heroId: string): Promise<GameResponse> {
    return this.lobby.selectHero(gameId, userId, heroId);
  }

  async selectAiHero(gameId: string, userId: string, heroId: string): Promise<GameResponse> {
    if (heroId !== 'random') {
      await this.validateHeroId(heroId);
    }
    return this.lifecycle.selectAiHero(gameId, userId, heroId);
  }

  private generateGameCode(): Promise<string> {
    return generateUniqueGameCode(this.prisma);
  }

  private async invalidateGameCache(gameId: string): Promise<void> {
    await this.redis.del(`${this.GAME_CACHE_PREFIX}${gameId}`);
  }

  private async invalidateGamesListCache(userId: string): Promise<void> {
    const statuses = ['PENDING', 'LOBBY', 'IN_PROGRESS', 'FINISHED', 'ABORTED', 'all'] as const;
    await Promise.all(
      statuses.map((status) => this.redis.del(`${this.GAMES_LIST_CACHE_PREFIX}${userId}:${status}`)),
    );
  }

  private async invalidateGamesListForBoth(
    hostId: string,
    opponentId: string | null,
  ): Promise<void> {
    if (opponentId && opponentId !== hostId) {
      await Promise.all([
        this.invalidateGamesListCache(hostId),
        this.invalidateGamesListCache(opponentId),
      ]);
      return;
    }
    await this.invalidateGamesListCache(hostId);
  }

  private async invalidateAvailableGamesCache(): Promise<void> {
    this.availableGamesEpoch = Date.now();
    const ops: Array<Promise<unknown>> = [
      this.redis.del('games:available:ONE_V_ONE'),
      this.redis.del('games:available:TWO_V_TWO'),
      this.redis.del('games:available:FREE_FOR_ALL'),
      this.redis.del('games:available:VS_AI'),
      this.redis.del('games:available:all'),
    ];
    if (typeof (this.redis as any)?.set === 'function') {
      ops.unshift(this.redis.set('games:available:epoch', String(this.availableGamesEpoch)));
    }
    await Promise.all(ops);
  }
}
