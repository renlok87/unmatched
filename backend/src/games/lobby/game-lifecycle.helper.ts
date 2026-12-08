import {
  BadRequestException,
  ForbiddenException,
  NotFoundException,
  type Logger,
} from '@nestjs/common';
import type { PrismaService } from '../../database/prisma.service';
import type { RedisService } from '../../redis/redis.service';
import type { GameInitializationService } from '../services/game-initialization.service';
import type { GameStateService } from '../game-state.service';
import type { AiTurnService } from '../services/ai-turn.service';
import type { CombatTimeoutService } from '../services/combat-timeout.service';
import { GameActionType } from '../models/game-action.model';
import { GameMode, GameStatus } from '../dto';
import type { GameResponse } from '../models';
import {
  AUTHORED_BOARD_IDS,
  hasApprovedBoardTopology,
  isSohoTestBoardDisabled,
} from '../default-board';
import { UE5_READY_HERO_NAME_SET } from '../../content/hero-tier';

/* eslint-disable @typescript-eslint/no-unsafe-enum-comparison */
/* eslint-disable @typescript-eslint/no-unsafe-assignment */

export interface GameLifecycleHost {
  readonly prisma: PrismaService;
  readonly redis: RedisService;
  readonly logger: Logger;
  readonly gameInitialization: GameInitializationService;
  readonly aiTurnService?: AiTurnService;
  readonly combatTimeoutService?: CombatTimeoutService;
  readonly gameStateService?: GameStateService;
  readonly aiUserEmail: string;
  readonly aiHeroRoster: readonly string[];
  getGame(gameId: string, bypassCache?: boolean): Promise<GameResponse>;
  publishLobby(gameId: string, eventType: string, payload: Record<string, unknown>): Promise<void>;
  recordLobbyAction(
    gameId: string,
    playerId: string,
    type: GameActionType,
    sequenceNumber: number,
    metadata?: Record<string, unknown>,
  ): Promise<void>;
  invalidateGameCache(gameId: string): Promise<void>;
  invalidateGamesListForBoth(hostId: string, opponentId: string | null): Promise<void>;
  invalidateAvailableGamesCache(): Promise<void>;
}

export class GameLifecycleHelper {
  private aiUserIdCache: string | null = null;

  constructor(private readonly host: GameLifecycleHost) {}

  async startGame(gameId: string, userId: string): Promise<GameResponse> {
    let game = await this.host.prisma.game.findUnique({
      where: { id: gameId },
      include: { players: true },
    });

    if (!game) {
      throw new NotFoundException('Игра не найдена');
    }

    if (game.hostId !== userId) {
      throw new ForbiddenException('Только хост может начать игру');
    }

    if (game.status !== GameStatus.LOBBY) {
      throw new BadRequestException('Игру можно начать только из лобби');
    }
    if (isSohoTestBoardDisabled(game.boardId)) {
      throw new BadRequestException('Выберите игровую доску в лобби');
    }

    // TBUG-017: perform read-only board validation before acquiring the Game FOR UPDATE row lock.
    if (typeof this.host.prisma.board?.findUnique === 'function') {
      const board = await this.host.prisma.board.findUnique({
        where: { id: game.boardId },
        select: { id: true, features: true },
      });
      if (!board) {
        throw new BadRequestException(`Доска ${game.boardId} не найдена`);
      }
      if (AUTHORED_BOARD_IDS.includes(game.boardId) && !hasApprovedBoardTopology(game.boardId, board.features)) {
        throw new BadRequestException('На сервере отсутствует утверждённая раскладка этой доски');
      }
    }

    if (game.mode === GameMode.VS_AI) {
      const aiNeedsSetup =
        !game.opponentId ||
        game.players.some((p) => p.userId === game.opponentId && !p.heroId);
      if (aiNeedsSetup) {
        await this.setupAiOpponent(gameId);
        game = await this.host.prisma.game.findUnique({
          where: { id: gameId },
          include: { players: true },
        });
        if (!game) throw new NotFoundException('Игра не найдена');
      }
    }

    if (game.mode !== GameMode.VS_AI && !game.opponentId) {
      throw new BadRequestException('Для начала игры нужен opponent');
    }

    const allReady = game.players.every((p) => p.isReady);
    if (!allReady) {
      throw new BadRequestException('Не все игроки готовы');
    }

    const heroIds = game.players.map((p) => p.heroId);
    if (heroIds.some((id) => !id)) {
      throw new BadRequestException('Каждый игрок должен выбрать героя');
    }
    if (new Set(heroIds).size !== heroIds.length) {
      throw new BadRequestException('Два игрока не могут играть одного героя');
    }

    // TBUG-017: pre-validate read-only hero existence before acquiring FOR UPDATE.
    const validHeroIds = heroIds.filter((id): id is string => Boolean(id));
    if (typeof this.host.prisma.hero?.findMany === 'function' && validHeroIds.length > 0) {
      const foundHeroes = await this.host.prisma.hero.findMany({
        where: { id: { in: validHeroIds } },
        select: { id: true, name: true },
      });
      const foundIds = new Set(foundHeroes.map((h) => h.id));
      const missingHeroId = validHeroIds.find((id) => !foundIds.has(id));
      if (missingHeroId) {
        throw new BadRequestException(`Герой ${missingHeroId} не найден`);
      }
    }

    let initialState: any = null;
    try {
      initialState = await this.host.prisma.$transaction(async (tx) => {
        await tx.$queryRaw`SELECT id FROM "Game" WHERE id = ${gameId} FOR UPDATE`;
        const [locked, roster] = await Promise.all([
          tx.game.findUnique({
            where: { id: gameId },
            select: { status: true, boardId: true },
          }),
          tx.gamePlayer.findMany({
            where: { gameId },
            orderBy: { seatOrder: 'asc' },
          }),
        ]);
        if (!locked || locked.status !== GameStatus.LOBBY) {
          throw new BadRequestException('Игру можно начать только из лобби');
        }
        if (isSohoTestBoardDisabled(locked.boardId)) {
          throw new BadRequestException('Выберите игровую доску в лобби');
        }
        if (!roster.every((p) => p.isReady)) {
          throw new BadRequestException('Не все игроки готовы');
        }
        const lockedHeroIds = roster.map((p) => p.heroId);
        if (lockedHeroIds.some((id) => !id)) {
          throw new BadRequestException('Каждый игрок должен выбрать героя');
        }
        if (new Set(lockedHeroIds).size !== lockedHeroIds.length) {
          throw new BadRequestException('Два игрока не могут играть одного героя');
        }
        await tx.game.update({
          where: { id: gameId },
          data: {
            status: GameStatus.IN_PROGRESS,
            startedAt: new Date(),
          },
        });

        return await this.host.gameInitialization.initializeGameState(gameId, tx);
      });
    } catch (error) {
      throw error instanceof BadRequestException
        ? error
        : new BadRequestException(
            `Не удалось инициализировать состояние игры: ${(error as Error).message}`,
          );
    }

    await Promise.all([
      this.host.invalidateGameCache(gameId),
      this.host.invalidateGamesListForBoth(game.hostId, game.opponentId),
      this.host.invalidateAvailableGamesCache(),
      this.host.recordLobbyAction(gameId, userId, GameActionType.GAME_STARTED, 1),
    ]);

    if (initialState && this.host.gameStateService) {
      await this.host.gameStateService.publishCommittedState(gameId, initialState);
    }

    if (game.mode === GameMode.VS_AI) {
      void this.host.aiTurnService?.maybeRunAiTurns(gameId).catch((e) =>
        this.host.logger.warn(`AI turn error after start (${gameId}): ${e}`),
      );
    }

    return await this.host.getGame(gameId, true);
  }

  private async getAiUserId(): Promise<string> {
    if (this.aiUserIdCache) return this.aiUserIdCache;
    const ai = await this.host.prisma.user.findUnique({
      where: { email: this.host.aiUserEmail },
      select: { id: true },
    });
    if (!ai) {
      throw new BadRequestException(
        `ИИ-оппонент не сидирован (${this.host.aiUserEmail}) — запустите prisma/seed-ai.ts`,
      );
    }
    this.aiUserIdCache = ai.id;
    return ai.id;
  }

  /** Позволяет хосту в VS_AI комнате выбрать героя ИИ заранее (heroId или 'random' из 36 UE5_READY). */
  async selectAiHero(gameId: string, userId: string, heroId: string): Promise<GameResponse> {
    const game = await this.host.prisma.game.findUnique({
      where: { id: gameId },
      include: { players: true },
    });
    if (!game) throw new NotFoundException('Игра не найдена');
    if (game.mode !== GameMode.VS_AI) {
      throw new BadRequestException('Выбор героя ИИ доступен только в режиме Против ИИ');
    }
    if (game.status !== GameStatus.LOBBY) {
      throw new BadRequestException('Героя ИИ можно выбрать только в лобби');
    }
    if (game.hostId !== userId) {
      throw new ForbiddenException('Героя ИИ выбирает хост');
    }

    const aiUserId = await this.getAiUserId();
    const hostPlayer = game.players.find((p) => p.userId === userId);
    let chosenHeroId = heroId;

    if (heroId === 'random') {
      const allHeroes = await this.host.prisma.hero.findMany({
        where: { cards: { some: {} } },
        select: { id: true, name: true },
      });
      const currentAiHero = game.players.find((p) => p.userId === aiUserId)?.heroId;
      const ue5Pool = allHeroes.filter(
        (h) => UE5_READY_HERO_NAME_SET.has(h.name) && h.id !== hostPlayer?.heroId,
      );
      const freshPool = ue5Pool.filter((h) => h.id !== currentAiHero);
      const pool = freshPool.length > 0 ? freshPool : ue5Pool.length > 0 ? ue5Pool : allHeroes.filter((h) => h.id !== hostPlayer?.heroId);
      if (pool.length === 0) {
        throw new BadRequestException('Нет доступных героев для ИИ-оппонента');
      }
      chosenHeroId = pool[Math.floor(Math.random() * pool.length)].id;
    } else {
      const hero = await this.host.prisma.hero.findUnique({
        where: { id: heroId },
        select: { id: true },
      });
      if (!hero) {
        throw new BadRequestException(`Герой ${heroId} не найден`);
      }
      if (hostPlayer?.heroId && hostPlayer.heroId === heroId) {
        throw new BadRequestException('ИИ не может играть тем же героем, что и вы');
      }
    }

    await this.host.prisma.$transaction(async (tx) => {
      await tx.$queryRaw`SELECT id FROM "Game" WHERE id = ${gameId} FOR UPDATE`;
      const locked = await tx.game.findUnique({
        where: { id: gameId },
        select: { status: true, mode: true },
      });
      if (!locked || locked.status !== GameStatus.LOBBY || locked.mode !== GameMode.VS_AI) {
        throw new BadRequestException('Героя ИИ можно выбрать только в лобби Против ИИ');
      }
      await tx.game.update({ where: { id: gameId }, data: { opponentId: aiUserId } });
      const existingAi = await tx.gamePlayer.findFirst({ where: { gameId, userId: aiUserId } });
      if (existingAi) {
        await tx.gamePlayer.update({
          where: { id: existingAi.id },
          data: { heroId: chosenHeroId, isReady: true },
        });
      } else {
        await tx.gamePlayer.create({
          data: { gameId, userId: aiUserId, heroId: chosenHeroId, seatOrder: 1, isReady: true },
        });
      }
    });

    await this.host.invalidateGameCache(gameId);
    return await this.host.getGame(gameId, true);
  }

  private async setupAiOpponent(gameId: string): Promise<void> {
    const aiUserId = await this.getAiUserId();

    const existing = await this.host.prisma.gamePlayer.findFirst({
      where: { gameId, userId: aiUserId },
      select: { id: true, heroId: true },
    });
    if (existing?.heroId) return;

    const [allHeroes, seated] = await Promise.all([
      this.host.prisma.hero.findMany({
        where: { cards: { some: {} } },
        select: { id: true, name: true, health: true },
      }),
      this.host.prisma.gamePlayer.findMany({
        where: { gameId },
        select: { userId: true, heroId: true },
      }),
    ]);
    const taken = new Set(
      seated.filter((p) => p.userId !== aiUserId && p.heroId).map((p) => p.heroId as string),
    );
    const heroes = allHeroes.filter((h) => !taken.has(h.id));
    if (heroes.length === 0) {
      throw new BadRequestException('Нет героев с картами для ИИ-оппонента');
    }
    const rosterHero = this.host.aiHeroRoster.map((name) => heroes.find((h) => h.name === name)).find(
      (h): h is (typeof heroes)[number] => Boolean(h),
    );
    const heroId =
      rosterHero?.id ??
      heroes.reduce((best, h) => ((h.health ?? 0) > (best.health ?? 0) ? h : best)).id;

    await this.host.prisma.$transaction(async (tx) => {
      await tx.game.update({ where: { id: gameId }, data: { opponentId: aiUserId } });
      if (existing) {
        await tx.gamePlayer.update({
          where: { id: existing.id },
          data: { heroId, isReady: true },
        });
      } else {
        await tx.gamePlayer.create({
          data: { gameId, userId: aiUserId, heroId, seatOrder: 1, isReady: true },
        });
      }
    });

    this.host.logger.log(`VS_AI: бот добавлен в игру ${gameId} (hero ${heroId})`);
  }

  async abortGame(gameId: string, userId: string, reason = 'aborted'): Promise<GameResponse> {
    const game = await this.host.prisma.game.findUnique({ where: { id: gameId } });
    if (!game) {
      throw new NotFoundException('Игра не найдена');
    }
    if (game.hostId !== userId && game.opponentId !== userId) {
      throw new ForbiddenException('Вы не можете прервать эту игру');
    }
    if (game.status === GameStatus.FINISHED || game.status === GameStatus.ABORTED) {
      throw new BadRequestException('Завершённую игру нельзя прервать');
    }

    const transition = await this.host.prisma.game.updateMany({
      where: {
        id: gameId,
        status: { in: [GameStatus.PENDING, GameStatus.LOBBY, GameStatus.IN_PROGRESS, GameStatus.PAUSED] },
      },
      data: {
        status: GameStatus.ABORTED,
        endedAt: new Date(),
      },
    });
    if (transition.count !== 1) {
      throw new BadRequestException('Завершённую игру нельзя прервать');
    }

    if (this.host.combatTimeoutService) {
      await this.host.combatTimeoutService.cancelAutoResolve(gameId).catch((err) => {
        this.host.logger.warn(`Failed to cancel combat timeouts on abort (${gameId}): ${err}`);
      });
    }
    this.host.gameStateService?.invalidateParticipantsCache(gameId);

    const invalidations = await Promise.allSettled([
      this.host.invalidateGameCache(gameId),
      this.host.redis.del(`gamestate:${gameId}`),
      this.host.invalidateGamesListForBoth(game.hostId, game.opponentId),
      this.host.invalidateAvailableGamesCache(),
    ]);
    for (const result of invalidations) {
      if (result.status === 'rejected') {
        this.host.logger.warn(`Game cache invalidation failed after abort: ${result.reason}`);
      }
    }

    let abortSeq = 0;
    try {
      abortSeq = (
        await this.host.prisma.gameState.findUnique({
          where: { gameId },
          select: { sequenceNumber: true },
        })
      )?.sequenceNumber ?? 0;
    } catch (error) {
      this.host.logger.warn(`Could not read abort sequence for ${gameId}: ${error}`);
    }
    await this.host.recordLobbyAction(gameId, userId, GameActionType.GAME_ABORTED, abortSeq, {
      reason,
    });

    await this.host.publishLobby(gameId, 'GAME_ENDED', { reason, abortedBy: userId });

    return await this.host.getGame(gameId, true);
  }
}
