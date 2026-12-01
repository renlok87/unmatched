import { ConflictException, type Logger } from '@nestjs/common';
import { Prisma } from '@prisma/client';
import type { RatingService } from '../../users/rating.service';
import type { GameState } from '../../game-engine/models';

export function winRatePercent(won: number, total: number): number {
  if (total === 0) return 0;
  return Math.round((won / total) * 100 * 100) / 100;
}

export function calculateDrawRatings(
  ratingService: RatingService,
  firstElo: number,
  secondElo: number,
): { first: number; second: number } {
  const k = ratingService.getKFactor();
  const firstExpected = 1 / (1 + Math.pow(10, (secondElo - firstElo) / 400));
  return {
    first: Math.round(firstElo + k * (0.5 - firstExpected)),
    second: Math.round(secondElo + k * (0.5 - (1 - firstExpected))),
  };
}

export async function applyFinishStats(
  tx: Prisma.TransactionClient,
  gameId: string,
  state: GameState,
  ratingService: RatingService,
  logger: Logger,
): Promise<void> {
  const winnerId = state.metadata.winnerId;

  const game = await tx.game.findUnique({
    where: { id: gameId },
    select: { hostId: true, opponentId: true },
  });
  const persisted = game?.opponentId && game.opponentId !== game.hostId
    ? [game.hostId, game.opponentId]
    : null;
  const stateIds = state.players.map((p) => p.userId);
  const compositionMatches =
    !!persisted &&
    stateIds.length === 2 &&
    new Set(stateIds).size === 2 &&
    persisted.every((id) => stateIds.includes(id));
  if (!compositionMatches || (!!winnerId && !persisted!.includes(winnerId))) {
    throw new ConflictException(
      `Terminal state of game ${gameId} does not match persisted participants ` +
        `(state: [${stateIds.join(', ')}], winner: ${winnerId ?? 'draw'}, ` +
        `game: [${persisted?.join(', ') ?? 'incomplete duel'}])`,
    );
  }
  const seatIds = [...stateIds].sort();
  await tx.userStats.createMany({
    data: seatIds.map((userId) => ({ userId })),
    skipDuplicates: true,
  });

  const locked = await tx.$queryRaw<
    { userId: string; gamesPlayed: number; gamesWon: number; gamesLost: number; currentElo: number; peakElo: number }[]
  >(Prisma.sql`
    SELECT "userId", "gamesPlayed", "gamesWon", "gamesLost", "currentElo", "peakElo"
    FROM "UserStats"
    WHERE "userId" IN (${seatIds[0]}, ${seatIds[1]})
    ORDER BY "userId"
    FOR UPDATE
  `);
  const statsById = new Map(locked.map((s) => [s.userId, s]));

  if (!winnerId) {
    const firstStats = statsById.get(seatIds[0]);
    const secondStats = statsById.get(seatIds[1]);
    if (!firstStats || !secondStats) {
      throw new Error(`UserStats rows missing after upsert for game ${gameId}`);
    }
    const ratings = calculateDrawRatings(ratingService, firstStats.currentElo, secondStats.currentElo);
    for (const [stats, newElo] of [
      [firstStats, ratings.first],
      [secondStats, ratings.second],
    ] as const) {
      await tx.userStats.update({
        where: { userId: stats.userId },
        data: {
          gamesPlayed: stats.gamesPlayed + 1,
          winRate: winRatePercent(stats.gamesWon, stats.gamesPlayed + 1),
          currentElo: newElo,
          peakElo: Math.max(stats.peakElo, newElo),
          lastPlayedAt: new Date(),
        },
      });
    }
    logger.log(
      `Game ${gameId}: draw stats updated — ${firstStats.userId} ${firstStats.currentElo} -> ${ratings.first}, ` +
        `${secondStats.userId} ${secondStats.currentElo} -> ${ratings.second}`,
    );
    return;
  }
  const loserId = stateIds.find((id) => id !== winnerId)!;
  const winnerStats = statsById.get(winnerId);
  const loserStats = statsById.get(loserId);
  if (!winnerStats || !loserStats) {
    throw new Error(`UserStats rows missing after upsert for game ${gameId}`);
  }
  const ratings = ratingService.calculateNewRatings(
    winnerStats.currentElo,
    loserStats.currentElo,
  );

  await tx.userStats.update({
    where: { userId: winnerId },
    data: {
      gamesPlayed: winnerStats.gamesPlayed + 1,
      gamesWon: winnerStats.gamesWon + 1,
      winRate: winRatePercent(winnerStats.gamesWon + 1, winnerStats.gamesPlayed + 1),
      currentElo: ratings.winner,
      peakElo: Math.max(winnerStats.peakElo, ratings.winner),
      lastPlayedAt: new Date(),
    },
  });
  await tx.userStats.update({
    where: { userId: loserId },
    data: {
      gamesPlayed: loserStats.gamesPlayed + 1,
      gamesLost: loserStats.gamesLost + 1,
      winRate: winRatePercent(loserStats.gamesWon, loserStats.gamesPlayed + 1),
      currentElo: ratings.loser,
      lastPlayedAt: new Date(),
    },
  });
  logger.log(
    `Game ${gameId}: stats updated — winner ${winnerId} ${winnerStats.currentElo} -> ${ratings.winner}, loser ${loserId} ${loserStats.currentElo} -> ${ratings.loser}`,
  );
}

export function validateGameState(state: GameState): { valid: boolean; errors: string[] } {
  const errors: string[] = [];

  if (!state.gameId) {
    errors.push('Missing gameId');
  }
  if (state.sequenceNumber < 0) {
    errors.push('Invalid sequenceNumber');
  }
  if (!state.currentTurnPlayerId) {
    errors.push('Missing currentTurnPlayerId');
  }
  if (!state.players || state.players.length === 0) {
    errors.push('No players in state');
  }
  if (
    state.currentTurnPlayerId &&
    !state.players?.find((p) => p.userId === state.currentTurnPlayerId)
  ) {
    errors.push('Current player not found in players list');
  }
  if (state.fighters) {
    state.fighters.forEach((f) => {
      if (!f.id) errors.push(`Fighter missing id`);
      if (!f.ownerId) errors.push(`Fighter ${f.id} missing ownerId`);
      if (f.health < 0) errors.push(`Fighter ${f.id} has negative health`);
    });
  }

  return { valid: errors.length === 0, errors };
}

export function computeGameStateDiff(oldState: GameState, newState: GameState): any {
  return {
    oldSequence: oldState.sequenceNumber,
    newSequence: newState.sequenceNumber,
    changes: {
      phase: oldState.phase !== newState.phase ? newState.phase : undefined,
      turnCount: oldState.turnCount !== newState.turnCount ? newState.turnCount : undefined,
      currentTurnPlayerId:
        oldState.currentTurnPlayerId !== newState.currentTurnPlayerId
          ? newState.currentTurnPlayerId
          : undefined,
    },
  };
}
