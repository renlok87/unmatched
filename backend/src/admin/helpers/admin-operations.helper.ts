import { NotFoundException } from '@nestjs/common';
import { GameMode, GameStatus } from '@prisma/client';
import type { AdminStatsDto } from '../dto/admin.dto';
import {
  type AdminHelperDeps,
  GAME_SORT_FIELDS,
  buildOrderBy,
  clampPagination,
} from './admin-common.helper';

export class AdminOperationsHelper {
  constructor(private readonly deps: AdminHelperDeps) {}

  async getStats(): Promise<AdminStatsDto> {
    const [totalUsers, totalHeroes, totalCards, totalBoards, totalGames] =
      await Promise.all([
        this.deps.prisma.user.count(),
        this.deps.prisma.hero.count(),
        this.deps.prisma.card.count(),
        this.deps.prisma.board.count(),
        this.deps.prisma.game.count(),
      ]);

    return {
      totalUsers,
      totalHeroes,
      totalCards,
      totalBoards,
      totalGames,
    };
  }

  async getAllGames(
    rawPage: number = 1,
    rawLimit: number = 20,
    search?: string,
    sortBy?: string,
    sortOrder?: 'asc' | 'desc',
  ) {
    const { page, limit } = clampPagination(rawPage, rawLimit);
    const where: any = {};
    if (search) {
      const searchConditions: any[] = [
        { id: { contains: search, mode: 'insensitive' as const } },
        { code: { contains: search, mode: 'insensitive' as const } },
      ];
      const statusCandidate = search.toUpperCase();
      if ((Object.values(GameStatus) as string[]).includes(statusCandidate)) {
        searchConditions.push({ status: statusCandidate as GameStatus });
      }
      where.OR = searchConditions;
    }

    const orderBy = buildOrderBy(sortBy, sortOrder, GAME_SORT_FIELDS);

    const [games, total] = await Promise.all([
      this.deps.prisma.game.findMany({
        where,
        skip: (page - 1) * limit,
        take: limit,
        orderBy,
        include: {
          host: { select: { id: true, username: true, avatar: true } },
          opponent: { select: { id: true, username: true, avatar: true } },
        },
      }),
      this.deps.prisma.game.count({ where }),
    ]);

    const gameIds = games.map((g) => g.id);
    const boardIds = [...new Set(games.map((g) => g.boardId))];
    const [gamePlayers, boards] = await Promise.all([
      this.deps.prisma.gamePlayer.findMany({
        where: { gameId: { in: gameIds } },
        include: {
          user: { select: { id: true, username: true, avatar: true } },
        },
      }),
      this.deps.prisma.board.findMany({
        where: { id: { in: boardIds } },
        select: { id: true, name: true },
      }),
    ]);

    const boardNameById = new Map(boards.map((b) => [b.id, b.name]));

    const items = games.map((game) => {
      const players = gamePlayers.filter((gp) => gp.gameId === game.id);
      return {
        id: game.id,
        code: game.code,
        mode: game.mode,
        status: game.status,
        createdAt: game.createdAt,
        boardId: game.boardId,
        boardName: boardNameById.get(game.boardId) ?? null,
        gamePlayers: players.map((gp) => ({
          id: gp.id,
          playerId: gp.userId,
          heroId: gp.heroId || undefined,
          status: gp.isReady ? 'READY' : 'PENDING',
          username: gp.user?.username,
          avatar: gp.user?.avatar,
        })),
      };
    });

    return {
      items,
      total,
      page,
      limit,
      totalPages: Math.ceil(total / limit),
    };
  }

  async getGameById(id: string) {
    const game = await this.deps.prisma.game.findUnique({ where: { id } });
    if (!game) {
      throw new NotFoundException('Игра не найдена');
    }

    const [gamePlayers, board] = await Promise.all([
      this.deps.prisma.gamePlayer.findMany({
        where: { gameId: id },
        include: {
          user: { select: { id: true, username: true, avatar: true } },
        },
      }),
      this.deps.prisma.board.findUnique({
        where: { id: game.boardId },
        select: { name: true },
      }),
    ]);

    return {
      id: game.id,
      code: game.code,
      mode: game.mode,
      status: game.status,
      createdAt: game.createdAt,
      startedAt: game.startedAt,
      finishedAt: game.endedAt,
      boardId: game.boardId,
      boardName: board?.name ?? null,
      gamePlayers: gamePlayers.map((gp) => ({
        id: gp.id,
        playerId: gp.userId,
        heroId: gp.heroId || undefined,
        status: gp.isReady ? 'READY' : 'PENDING',
        username: gp.user?.username,
        avatar: gp.user?.avatar,
      })),
    };
  }

  async cleanupGames(input: {
    finishedOlderThanDays?: number;
    abortStuckInProgress?: boolean;
    stuckMinutes?: number;
  }): Promise<{ deleted: number; aborted: number }> {
    const days = input.finishedOlderThanDays ?? 7;
    const deleteCutoff = new Date(Date.now() - days * 24 * 60 * 60 * 1000);

    const { count: deleted } = await this.deps.prisma.game.deleteMany({
      where: {
        status: { in: [GameStatus.FINISHED, GameStatus.ABORTED] },
        updatedAt: { lt: deleteCutoff },
      },
    });

    let aborted = 0;
    if (input.abortStuckInProgress) {
      const stuckMinutes = input.stuckMinutes ?? 60;
      const stuckCutoff = new Date(Date.now() - stuckMinutes * 60 * 1000);

      const { count } = await this.deps.prisma.game.updateMany({
        where: {
          status: { in: [GameStatus.IN_PROGRESS, GameStatus.PAUSED] },
          updatedAt: { lt: stuckCutoff },
        },
        data: {
          status: GameStatus.ABORTED,
          endedAt: new Date(),
        },
      });
      aborted = count;
    }

    return { deleted, aborted };
  }

  async getMatchmakingQueue() {
    const modes = Object.values(GameMode);
    const entriesByMode = await Promise.all(
      modes.map((mode) => this.deps.queueManager.getAllEntries(mode)),
    );

    const userIds = [
      ...new Set(entriesByMode.flat().map((entry) => entry.userId)),
    ];
    const users = userIds.length
      ? await this.deps.prisma.user.findMany({
          where: { id: { in: userIds } },
          select: { id: true, username: true, avatar: true },
        })
      : [];
    const userById = new Map(users.map((user) => [user.id, user]));

    const items = entriesByMode.flatMap((entries, modeIndex) => {
      const mode = modes[modeIndex];
      const sorted = [...entries].sort((a, b) => a.rating - b.rating);
      return sorted.map((entry, index) => {
        const user = userById.get(entry.userId);
        return {
          id: `${mode}:${entry.userId}`,
          userId: entry.userId,
          username: user?.username ?? entry.userId,
          avatar: user?.avatar ?? null,
          mode,
          elo: entry.rating,
          joinedAt: entry.joinedAt,
          position: index + 1,
        };
      });
    });

    return {
      items,
      total: items.length,
      activeQueues: entriesByMode.filter((entries) => entries.length > 0).length,
    };
  }
}
