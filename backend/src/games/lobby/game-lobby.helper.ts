import {
  BadRequestException,
  ConflictException,
  ForbiddenException,
  NotFoundException,
  type Logger,
} from '@nestjs/common';
import type { PrismaService } from '../../database/prisma.service';
import type { GameStateService } from '../game-state.service';
import { GameActionType } from '../models/game-action.model';
import { GameMode, GameStatus } from '../dto';
import type { GameResponse } from '../models';
import { MaxActiveGamesException } from '../exceptions/game.exceptions';
import {
  REAL_BOARD_IDS,
  SOHO_TEST_BOARD_ID,
  hasApprovedBoardTopology,
  isSohoTestBoardEnabled,
} from '../default-board';

/* eslint-disable @typescript-eslint/no-unsafe-enum-comparison */

export interface GameLobbyHost {
  readonly prisma: PrismaService;
  readonly logger: Logger;
  readonly gameStateService?: GameStateService;
  readonly maxActiveGames: number;
  getGame(gameId: string, bypassCache?: boolean): Promise<GameResponse>;
  validateHeroId(heroId: string): Promise<void>;
  abortGame(gameId: string, userId: string, reason?: string): Promise<GameResponse>;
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

export class GameLobbyHelper {
  constructor(private readonly host: GameLobbyHost) {}

  async joinGame(gameId: string, userId: string, heroId?: string): Promise<GameResponse> {
    const activeGamesCount = await this.host.prisma.game.count({
      where: {
        OR: [{ hostId: userId }, { opponentId: userId }],
        status: {
          in: [GameStatus.PENDING, GameStatus.LOBBY, GameStatus.IN_PROGRESS, GameStatus.PAUSED],
        },
      },
    });
    if (activeGamesCount >= this.host.maxActiveGames) {
      throw new MaxActiveGamesException(activeGamesCount, this.host.maxActiveGames);
    }

    const outcome = await this.host.prisma.$transaction(async (tx) => {
      await tx.$queryRaw`SELECT id FROM "Game" WHERE id = ${gameId} FOR UPDATE`;

      const game = await tx.game.findUnique({
        where: { id: gameId },
        include: { players: true },
      });

      if (!game) {
        throw new NotFoundException('Игра не найдена');
      }

      if (game.status !== GameStatus.LOBBY && game.status !== GameStatus.PENDING) {
        throw new BadRequestException(
          'Нельзя присоединиться к игре, которая уже началась или завершилась',
        );
      }

      if (game.mode === GameMode.VS_AI) {
        throw new BadRequestException('Нельзя присоединиться к игре против ИИ');
      }

      if (game.hostId === userId) {
        throw new BadRequestException('Вы уже являетесь хостом этой игры');
      }

      if (game.opponentId) {
        if (game.opponentId === userId) {
          return { alreadyJoined: true as const, hostId: game.hostId };
        }
        throw new ConflictException('Игра уже заполнена');
      }

      const existingPlayer = game.players.find((p) => p.userId === userId);
      if (existingPlayer) {
        throw new BadRequestException('Вы уже участвуете в этой игре');
      }

      if (heroId) {
        const duplicateHero = game.players.find((p) => p.heroId === heroId);
        if (duplicateHero) {
          throw new BadRequestException('Герой уже выбран другим игроком этой игры');
        }
      }

      const claimed = await tx.game.updateMany({
        where: {
          id: gameId,
          status: { in: [GameStatus.LOBBY, GameStatus.PENDING] },
          mode: { not: GameMode.VS_AI },
          opponentId: null,
        },
        data: { opponentId: userId },
      });
      if (claimed.count !== 1) {
        throw new ConflictException('Игра уже заполнена');
      }

      await tx.gamePlayer.create({
        data: {
          gameId,
          userId,
          heroId,
          seatOrder: 1,
        },
      });

      return { alreadyJoined: false as const, hostId: game.hostId };
    });

    if (outcome.alreadyJoined) {
      return await this.host.getGame(gameId);
    }

    this.host.gameStateService?.invalidateParticipantsCache(gameId);

    await this.host.invalidateGameCache(gameId);
    await this.host.invalidateGamesListForBoth(outcome.hostId, userId);
    await this.host.invalidateAvailableGamesCache();

    await this.host.recordLobbyAction(gameId, userId, GameActionType.GAME_JOINED, 0);

    const joinedUser = await this.host.prisma.user.findUnique({
      where: { id: userId },
      select: { username: true },
    });
    await this.host.publishLobby(gameId, 'PLAYER_JOINED', {
      userId,
      username: joinedUser?.username,
    });

    return await this.host.getGame(gameId);
  }

  async leaveGame(gameId: string, userId: string): Promise<void> {
    const outcome = await this.host.prisma.$transaction(async (tx) => {
      await tx.$queryRaw`SELECT id FROM "Game" WHERE id = ${gameId} FOR UPDATE`;
      const game = await tx.game.findUnique({
        where: { id: gameId },
        select: { hostId: true, opponentId: true, status: true },
      });
      if (!game) throw new NotFoundException('Игра не найдена');
      if (game.hostId !== userId && game.opponentId !== userId) {
        throw new ForbiddenException('Вы не участвуете в этой игре');
      }

      const participants = { hostId: game.hostId, opponentId: game.opponentId };
      if (game.status === GameStatus.FINISHED || game.status === GameStatus.ABORTED) {
        return { kind: 'terminal' as const, ...participants };
      }
      if (game.status === GameStatus.IN_PROGRESS) {
        return { kind: 'abort' as const, ...participants };
      }

      if (game.hostId === userId) {
        if (game.opponentId) {
          await tx.game.update({
            where: { id: gameId },
            data: { hostId: game.opponentId, opponentId: null },
          });
          await tx.gamePlayer.deleteMany({ where: { gameId, userId } });
          await tx.gamePlayer.updateMany({
            where: { gameId, userId: game.opponentId },
            data: { seatOrder: 0 },
          });
        } else {
          await tx.gamePlayer.deleteMany({ where: { gameId } });
          await tx.game.delete({ where: { id: gameId } });
        }
      } else {
        await tx.game.update({ where: { id: gameId }, data: { opponentId: null } });
        await tx.gamePlayer.deleteMany({ where: { gameId, userId } });
      }
      return { kind: 'left' as const, ...participants };
    });

    if (outcome.kind === 'terminal') return;
    if (outcome.kind === 'abort') {
      try {
        await this.host.abortGame(gameId, userId, 'player_left');
      } catch (error) {
        if (!(error instanceof BadRequestException)) throw error;
        const current = await this.host.prisma.game.findUnique({ where: { id: gameId } });
        if (current?.status !== GameStatus.FINISHED && current?.status !== GameStatus.ABORTED) {
          throw error;
        }
      }
      return;
    }

    this.host.gameStateService?.invalidateParticipantsCache(gameId);
    await this.host.invalidateGameCache(gameId);
    await this.host.invalidateGamesListForBoth(outcome.hostId, outcome.opponentId);
    await this.host.invalidateAvailableGamesCache();

    await this.host.publishLobby(gameId, 'PLAYER_LEFT', { userId });
  }

  async toggleReady(gameId: string, userId: string): Promise<GameResponse> {
    await this.host.prisma.$transaction(async (tx) => {
      await tx.$queryRaw`SELECT id FROM "Game" WHERE id = ${gameId} FOR UPDATE`;
      const locked = await tx.game.findUnique({
        where: { id: gameId },
        select: { status: true },
      });
      if (!locked) {
        throw new NotFoundException('Игра не найдена');
      }
      if (locked.status !== GameStatus.LOBBY) {
        throw new BadRequestException('Готовность можно менять только в лобби');
      }

      const player = await tx.gamePlayer.findUnique({
        where: { gameId_userId: { gameId, userId } },
      });
      if (!player) {
        throw new NotFoundException('Вы не участвуете в этой игре');
      }

      await tx.gamePlayer.update({
        where: { id: player.id },
        data: { isReady: !player.isReady },
      });
    });

    await this.host.invalidateGameCache(gameId);
    return await this.host.getGame(gameId);
  }

  async selectBoard(gameId: string, userId: string, boardId: string): Promise<GameResponse> {
    const game = await this.host.prisma.game.findUnique({ where: { id: gameId } });
    if (!game) {
      throw new NotFoundException('Игра не найдена');
    }
    if (game.status !== GameStatus.LOBBY) {
      throw new BadRequestException('Поле можно выбрать только в лобби');
    }
    if (game.hostId !== userId) {
      throw new ForbiddenException('Поле выбирает хост');
    }
    if (!REAL_BOARD_IDS.includes(boardId) && !(boardId === SOHO_TEST_BOARD_ID && isSohoTestBoardEnabled())) {
      throw new BadRequestException('Выбрать можно только утверждённые игровые доски');
    }
    const board = await this.host.prisma.board.findUnique({ where: { id: boardId }, select: { id: true, features: true } });
    if (!board) {
      throw new BadRequestException(`Доска ${boardId} не найдена`);
    }
    if (!hasApprovedBoardTopology(boardId, board.features)) {
      throw new BadRequestException('На сервере отсутствует утверждённая раскладка этой доски');
    }
    if (game.boardId !== boardId) {
      await this.host.prisma.$transaction(async (tx) => {
        await tx.$queryRaw`SELECT id FROM "Game" WHERE id = ${gameId} FOR UPDATE`;
        const locked = await tx.game.findUnique({
          where: { id: gameId },
          select: { status: true, hostId: true },
        });
        if (!locked || locked.status !== GameStatus.LOBBY) {
          throw new BadRequestException('Поле можно выбрать только в лобби');
        }
        if (locked.hostId !== userId) {
          throw new ForbiddenException('Поле выбирает хост');
        }
        await tx.game.update({ where: { id: gameId }, data: { boardId } });
        if (game.mode !== GameMode.VS_AI) {
          await tx.gamePlayer.updateMany({
            where: { gameId, userId: { not: userId } },
            data: { isReady: false },
          });
        }
      });
      await this.host.invalidateGameCache(gameId);
    }
    return await this.host.getGame(gameId);
  }

  async selectHero(gameId: string, userId: string, heroId: string): Promise<GameResponse> {
    await this.host.validateHeroId(heroId);

    const game = await this.host.prisma.game.findUnique({ where: { id: gameId } });
    if (!game) {
      throw new NotFoundException('Игра не найдена');
    }
    if (game.status !== GameStatus.LOBBY) {
      throw new BadRequestException('Героя можно выбрать только в лобби');
    }

    const player = await this.host.prisma.gamePlayer.findUnique({
      where: { gameId_userId: { gameId, userId } },
    });
    if (!player) {
      throw new NotFoundException('Вы не участвуете в этой игре');
    }

    await this.host.prisma.$transaction(async (tx) => {
      await tx.$queryRaw`SELECT id FROM "Game" WHERE id = ${gameId} FOR UPDATE`;
      const locked = await tx.game.findUnique({
        where: { id: gameId },
        select: { status: true, mode: true },
      });
      if (!locked || locked.status !== GameStatus.LOBBY) {
        throw new BadRequestException('Героя можно выбрать только в лобби');
      }
      const roster = await tx.gamePlayer.findMany({ where: { gameId } });
      const rival = roster.find((p) => p.userId !== userId && p.heroId === heroId);
      if (rival) {
        if (locked.mode === GameMode.VS_AI) {
          // В VS_AI хост всегда может забрать любого героя; боту подбирается другой свободный.
          await tx.gamePlayer.update({
            where: { id: rival.id },
            data: { heroId: null },
          });
        } else {
          throw new BadRequestException('Герой уже выбран другим игроком этой игры');
        }
      }
      await tx.gamePlayer.update({
        where: { id: player.id },
        data: { heroId },
      });
    });

    await this.host.invalidateGameCache(gameId);
    return await this.host.getGame(gameId);
  }
}
