import * as crypto from 'node:crypto';
import type { PrismaService } from '../../database/prisma.service';
import { GameStatus, GameMode } from '../dto';
import { GameResponse } from '../models';

/* eslint-disable @typescript-eslint/no-unsafe-assignment */
/* eslint-disable @typescript-eslint/no-unsafe-member-access */
/* eslint-disable @typescript-eslint/no-unsafe-call */

export const GAME_FULL_INCLUDE = {
  host: {
    select: {
      id: true,
      username: true,
      avatar: true,
    },
  },
  opponent: {
    select: {
      id: true,
      username: true,
      avatar: true,
    },
  },
  players: {
    include: {
      user: {
        select: {
          id: true,
          username: true,
          avatar: true,
        },
      },
    },
    orderBy: {
      seatOrder: 'asc' as const,
    },
  },
  state: true,
};

/**
 * Сгенерировать уникальный короткий код для игры (формат XXXXXX, 6 символов)
 */
export async function generateUniqueGameCode(prisma: PrismaService): Promise<string> {
  const chars = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789';
  let code: string;
  let attempts = 0;
  const maxAttempts = 10;

  do {
    code = Array.from({ length: 6 }, () =>
      chars[Math.floor(Math.random() * chars.length)],
    ).join('');
    attempts++;

    const existing = await prisma.game.findUnique({
      where: { code },
      select: { id: true },
    });

    if (!existing) {
      return code;
    }
  } while (attempts < maxAttempts);

  return `GM-${crypto.randomUUID().slice(0, 8).toUpperCase()}`;
}

/**
 * Маппинг Prisma модели в Response DTO
 */
export function mapToGameResponse(game: any): GameResponse {
  return {
    id: game.id,
    code: game.code,
    status: game.status as GameStatus,
    mode: game.mode as GameMode,
    hostId: game.hostId,
    host: {
      id: game.host.id,
      userId: game.host.id,
      username: game.host.username,
      avatar: game.host.avatar,
      isReady: game.players.find((p: any) => p.userId === game.hostId)?.isReady ?? false,
      hasPassed: false,
      seatOrder: 0,
      heroId: game.players.find((p: any) => p.userId === game.hostId)?.heroId ?? null,
    },
    opponentId: game.opponentId,
    opponent: game.opponent
      ? {
          id: game.opponent.id,
          userId: game.opponent.id,
          username: game.opponent.username,
          avatar: game.opponent.avatar,
          isReady: game.players.find((p: any) => p.userId === game.opponentId)?.isReady ?? false,
          hasPassed: false,
          seatOrder: 1,
          heroId: game.players.find((p: any) => p.userId === game.opponentId)?.heroId ?? null,
        }
      : null,
    boardId: game.boardId,
    boardState: game.boardState,
    createdAt: game.createdAt,
    updatedAt: game.updatedAt,
    startedAt: game.startedAt,
    endedAt: game.endedAt,
    winnerId: game.winnerId,
    version: game.version,
    players: game.players.map((p: any) => ({
      id: p.id,
      userId: p.user.id,
      username: p.user.username,
      avatar: p.user.avatar,
      heroId: p.heroId,
      isReady: p.isReady,
      hasPassed: p.hasPassed,
      seatOrder: p.seatOrder,
    })),
    phase: game.state?.phase ? game.state.phase : null,
    currentTurn: game.state?.turnCount ?? null,
  };
}
