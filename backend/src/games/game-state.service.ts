import { ConflictException, Injectable, Logger, NotFoundException, Optional } from '@nestjs/common';
import { Prisma } from '@prisma/client';
import { PrismaService } from '../database/prisma.service';
import { RedisService } from '../redis/redis.service';
import { DistributedLockService } from '../common/services/distributed-lock.service';
import { RatingService } from '../users/rating.service';
import { GameSubscriptionService } from './game-subscription.service';
import { GamePhase, GameEvent, GameStatus } from './dto';
import { ConcurrentModificationException } from './exceptions/game.exceptions';
import type {
  GameState,
  GameStatePlayer,
  GameStateMetadata,
  Fighter,
  FighterEffect,
  Card,
  DeckState,
  HandZone,
  HandCard,
  BoardState,
} from '../game-engine/models';
import { FighterType, CardType, createEmptyBoardState } from '../game-engine/models';
import {
  REPLAY_FORMAT_VERSION,
  engineVersion,
  type StartSnapshot,
} from './replay/replay-format';
import {
  type SerializedGameState,
  type SerializedPlayer,
  type SerializedFighter,
  type SerializedCombatInfo,
  type SerializedDeck,
  type SerializedHand,
  type SerializedHandCard,
  type SerializedBoard,
  serializeGameState,
  deserializeGameState,
  reviveCachedGameState,
} from './state/game-state-serialization';
import {
  filterPrivateGameState,
  buildPublicDeckLists,
} from './state/game-state-projection';
import {
  type JournalEntry,
  type SaveStateOptions,
  JOURNAL_PAGE_SIZE,
  buildJournalRows,
  compareJournalRows,
  mapJournalActionsToEvents,
} from './state/game-state-journal';
import {
  applyFinishStats,
  validateGameState,
  computeGameStateDiff,
} from './state/game-state-finish-stats';

/* eslint-disable @typescript-eslint/no-unsafe-assignment */
/* eslint-disable @typescript-eslint/no-unsafe-member-access */
/* eslint-disable @typescript-eslint/no-unsafe-call */
/* eslint-disable @typescript-eslint/no-redundant-type-constituents */
/* eslint-disable @typescript-eslint/no-unsafe-argument */

export type {
  GameState,
  GameStatePlayer,
  GameStateMetadata,
  Fighter,
  FighterEffect,
  Card,
  DeckState,
  HandZone,
  HandCard,
  BoardState,
  SerializedGameState,
  SerializedPlayer,
  SerializedFighter,
  SerializedCombatInfo,
  SerializedDeck,
  SerializedHand,
  SerializedHandCard,
  SerializedBoard,
  JournalEntry,
  SaveStateOptions,
};
export { FighterType, CardType, serializeGameState, deserializeGameState, buildJournalRows };

/**
 * GameStateService управляет состоянием игры:
 * - Сохранение/загрузка из БД и кеширование в Redis
 * - Сериализация/десериализация (./state/game-state-serialization.ts)
 * - Фильтрация приватных данных и публичные колоды (./state/game-state-projection.ts)
 * - Журнал событий (./state/game-state-journal.ts) и финишная статистика (./state/game-state-finish-stats.ts)
 */
@Injectable()
export class GameStateService {
  private readonly logger = new Logger(GameStateService.name);
  private readonly STATE_CACHE_TTL = 600;
  private readonly STATE_CACHE_PREFIX = 'gamestate:';
  private readonly PARTICIPANTS_CACHE_TTL_MS = 10_000;
  private readonly participantsCache = new Map<string, { ids: Set<string>; expiresAt: number }>();

  constructor(
    private prisma: PrismaService,
    private redis: RedisService,
    @Optional() private gameSubscriptionService?: GameSubscriptionService,
    @Optional() private ratingService: RatingService = new RatingService(prisma),
    @Optional() private readonly lockService?: DistributedLockService,
  ) {}

  invalidateParticipantsCache(gameId: string): void {
    this.participantsCache.delete(gameId);
  }

  async isUserBanned(userId: string): Promise<boolean> {
    if (typeof (this.redis as any)?.getUserBannedAt === 'function') {
      const bannedAt = await this.redis.getUserBannedAt(userId);
      if (bannedAt !== null) return true;
    }
    return false;
  }

  async saveState(
    gameId: string,
    state: GameState,
    options: SaveStateOptions & { tx?: Prisma.TransactionClient; skipPublish?: boolean } = {},
  ): Promise<void> {
    const t0 = Date.now();
    const serialized = this.serialize(state);
    const journal = buildJournalRows(gameId, state, serialized, options.journal ?? []);
    const serializeMs = Date.now() - t0;

    const stateColumns = {
      state: serialized as any,
      sequenceNumber: state.sequenceNumber,
      currentTurnPlayerId: state.currentTurnPlayerId,
      phase: state.phase,
      turnCount: state.turnCount,
    };

    const persistInTx = async (tx: Prisma.TransactionClient) => {
      const isTerminal = state.phase === GamePhase.GAME_OVER;
      const transition = await tx.game.updateMany({
        where: { id: gameId, status: GameStatus.IN_PROGRESS },
        data: isTerminal
          ? {
              status: GameStatus.FINISHED,
              winnerId: state.metadata.winnerId ?? null,
              endedAt: new Date(),
              version: state.sequenceNumber,
            }
          : { version: state.sequenceNumber },
      });
      if (transition.count !== 1) {
        throw new ConflictException('Only an in-progress game can save state');
      }

      // TBUG-017: conditional UPDATE for seq > 1 eliminates the redundant full-JSON
      // GameState read before writing while preserving exact sequenceNumber optimistic locking.
      if (state.sequenceNumber > 1 && typeof tx.gameState?.updateMany === 'function') {
        const updated = await tx.gameState.updateMany({
          where: { gameId, sequenceNumber: state.sequenceNumber - 1 },
          data: stateColumns,
        });
        if (updated.count !== 1) {
          const existing = await tx.gameState.findUnique({
            where: { gameId },
            select: { sequenceNumber: true },
          });
          if (existing) {
            throw new ConcurrentModificationException(existing.sequenceNumber, state.sequenceNumber);
          }
          await tx.gameState.upsert({
            where: { gameId },
            create: { gameId, ...stateColumns },
            update: stateColumns,
          });
        }
      } else {
        const existing = await tx.gameState.findUnique({
          where: { gameId },
          select: { sequenceNumber: true },
        });
        if (existing && existing.sequenceNumber !== state.sequenceNumber - 1) {
          throw new ConcurrentModificationException(existing.sequenceNumber, state.sequenceNumber);
        }

        await tx.gameState.upsert({
          where: { gameId },
          create: { gameId, ...stateColumns },
          update: stateColumns,
        });
      }

      if (options.startSnapshot) {
        const snapshot: StartSnapshot = {
          format: REPLAY_FORMAT_VERSION,
          engine: engineVersion(),
          state: serialized,
        };
        await tx.gameStateSnapshot.create({
          data: { gameId, sequence: state.sequenceNumber, fullState: snapshot as any },
        });
      }
      if (journal.length > 0) {
        await tx.gameAction.createMany({ data: journal });
      }

      if (isTerminal) {
        await applyFinishStats(tx, gameId, state, this.ratingService, this.logger);
      }
    };

    if (options.tx) {
      await persistInTx(options.tx);
      return;
    }

    const txStart = Date.now();
    await this.prisma.$transaction(persistInTx);
    const txMs = Date.now() - txStart;

    const publishStart = Date.now();
    await this.publishCommittedState(gameId, state, options.skipPublish, true);
    const publishMs = Date.now() - publishStart;

    const totalMs = serializeMs + txMs + publishMs;
    if (totalMs >= 250) {
      this.logger.warn(
        `Slow saveState(${gameId} seq=${state.sequenceNumber}): total=${totalMs}ms (serialize=${serializeMs}ms, tx=${txMs}ms, publish=${publishMs}ms)`,
      );
    }
  }

  async publishCommittedState(
    gameId: string,
    state: GameState,
    skipPublish: boolean = false,
    justCommitted: boolean = false,
  ): Promise<void> {
    if (!justCommitted || state.phase === GamePhase.GAME_OVER) {
      if (!(await this.isCurrentSavedState(gameId, state))) {
        this.logger.debug(`Skipping superseded state ${gameId} seq ${state.sequenceNumber}`);
        return;
      }
    }

    if (state.phase === GamePhase.GAME_OVER) {
      const keys = [
        `game:${gameId}`,
        ...state.players.flatMap((p) => [
          `games:list:${p.userId}:all`,
          `games:list:${p.userId}:PENDING`,
          `games:list:${p.userId}:LOBBY`,
          `games:list:${p.userId}:IN_PROGRESS`,
          `games:list:${p.userId}:FINISHED`,
          `games:list:${p.userId}:ABORTED`,
        ]),
      ];
      await Promise.allSettled(
        keys.map(async (key) => {
          try {
            await this.redis.del(key);
          } catch (e) {
            this.logger.warn(`Game cache invalidation failed for ${key}: ${e}`);
          }
        }),
      );
    }

    try {
      await this.cacheState(gameId, state);
    } catch (error) {
      this.logger.warn(`Game state cache write failed after commit: ${error}`);
    }
    if (!(await this.isCurrentSavedState(gameId, state))) {
      this.logger.debug(`Skipping superseded state publication ${gameId} seq ${state.sequenceNumber}`);
      return;
    }
    if (!skipPublish && this.gameSubscriptionService) {
      try {
        await this.gameSubscriptionService.publishGameUpdate(gameId, 'STATE_UPDATED', state);
      } catch (error) {
        this.logger.warn(`Game state publication failed after commit: ${error}`);
      }
    }
  }

  private async isCurrentSavedState(gameId: string, state: GameState): Promise<boolean> {
    try {
      const game = await this.prisma.game.findUnique({
        where: { id: gameId },
        select: { status: true, version: true },
      });
      const expectedStatus = state.phase === GamePhase.GAME_OVER
        ? GameStatus.FINISHED
        : GameStatus.IN_PROGRESS;
      return game?.status === expectedStatus && game.version === state.sequenceNumber;
    } catch (error) {
      this.logger.warn(`Game status check failed after state commit: ${error}`);
      return false;
    }
  }

  async loadState(gameId: string): Promise<GameState> {
    const cached = await this.getCachedState(gameId);
    if (cached) {
      return cached;
    }

    const gameState = await this.prisma.gameState.findUnique({ where: { gameId } });
    if (!gameState) {
      throw new NotFoundException(`Состояние игры ${gameId} не найдено`);
    }

    const state = this.deserialize(gameState.state as any);
    await this.cacheState(gameId, state);
    return state;
  }

  async cacheState(gameId: string, state: GameState): Promise<void> {
    const cacheKey = `${this.STATE_CACHE_PREFIX}${gameId}`;
    await this.redis.setJsonex(cacheKey, this.STATE_CACHE_TTL, state);
  }

  async getCachedState(gameId: string): Promise<GameState | null> {
    const cacheKey = `${this.STATE_CACHE_PREFIX}${gameId}`;
    const cached = await this.redis.getJson<GameState>(cacheKey);
    if (!cached) return null;
    const game = await this.prisma.game.findUnique({
      where: { id: gameId },
      select: { status: true, version: true },
    });
    const expectedStatus = cached.phase === GamePhase.GAME_OVER
      ? GameStatus.FINISHED
      : GameStatus.IN_PROGRESS;
    if (game?.status !== expectedStatus || game.version !== cached.sequenceNumber) {
      return null;
    }
    return reviveCachedGameState(cached);
  }

  async invalidateStateCache(gameId: string): Promise<void> {
    const cacheKey = `${this.STATE_CACHE_PREFIX}${gameId}`;
    await this.redis.del(cacheKey);
  }

  serialize(state: GameState): SerializedGameState {
    return serializeGameState(state);
  }

  deserialize(data: SerializedGameState | any): GameState {
    return deserializeGameState(data);
  }

  async isParticipant(gameId: string, userId: string): Promise<boolean> {
    const now = Date.now();
    const cached = this.participantsCache.get(gameId);
    if (cached && cached.expiresAt > now) {
      return cached.ids.has(userId);
    }

    if (typeof this.prisma.gamePlayer?.findMany === 'function') {
      const players = await this.prisma.gamePlayer.findMany({
        where: { gameId },
        select: { userId: true },
      });
      if (Array.isArray(players)) {
        const ids = new Set(players.map((p) => p.userId));
        if (this.participantsCache.size >= 2000) {
          const oldest = this.participantsCache.keys().next().value;
          if (oldest !== undefined) this.participantsCache.delete(oldest);
        }
        this.participantsCache.set(gameId, {
          ids,
          expiresAt: now + this.PARTICIPANTS_CACHE_TTL_MS,
        });
        return ids.has(userId);
      }
    }

    const player = await this.prisma.gamePlayer.findUnique({
      where: { gameId_userId: { gameId, userId } },
      select: { id: true },
    });
    return player !== null;
  }

  filterPrivateData(state: GameState, playerId: string): GameState {
    return filterPrivateGameState(state, playerId);
  }

  publicDeckLists(state: GameState) {
    return buildPublicDeckLists(state);
  }

  async createInitialState(gameId: string, playerIds: string[]): Promise<GameState> {
    const players = await this.prisma.gamePlayer.findMany({
      where: { gameId },
      include: { user: true },
    });

    return {
      gameId,
      sequenceNumber: 1,
      phase: GamePhase.SETUP,
      turnCount: 0,
      currentTurnPlayerId: players[0]?.userId || '',
      players: players.map((p) => ({
        userId: p.userId,
        heroId: p.heroId || '',
        health: 100,
        maxHealth: 100,
        fighterIds: [],
        isAlive: true,
      })),
      fighters: [],
      decks: playerIds.reduce((acc, uid) => ({ ...acc, [uid]: { cards: [], drawPile: [] } }), {}),
      discardPiles: {},
      handZones: playerIds.reduce((acc, uid) => ({ ...acc, [uid]: { cards: [], maxSize: 7 } }), {}),
      boardState: createEmptyBoardState(20, 20),
      metadata: {
        lastActionAt: new Date(),
        lastActionBy: players[0]?.userId || '',
        version: 1,
      },
    };
  }

  async updateWithLock(
    gameId: string,
    expectedSequence: number,
    updateFn: (state: GameState) => GameState,
  ): Promise<GameState> {
    const run = async (): Promise<GameState> => {
      const currentState = await this.loadState(gameId);

      if (currentState.sequenceNumber !== expectedSequence) {
        throw new ConcurrentModificationException(expectedSequence, currentState.sequenceNumber);
      }

      const updated = updateFn(currentState);
      const newState: GameState = {
        ...updated,
        sequenceNumber: expectedSequence + 1,
        metadata: {
          ...updated.metadata,
          lastActionAt: new Date(),
        },
      };

      await this.saveState(gameId, newState);
      return newState;
    };

    if (this.lockService) {
      return await this.lockService.withLockOptions(`game:${gameId}`, run, {
        ttl: 10000,
        retryCount: 3,
        retryDelay: 50,
      });
    }

    return await this.redis.withLock(`lock:game:${gameId}`, run, 10000);
  }

  async getSequenceNumber(gameId: string): Promise<number> {
    const gameState = await this.prisma.gameState.findUnique({
      where: { gameId },
      select: { sequenceNumber: true },
    });
    return gameState?.sequenceNumber ?? 0;
  }

  validateState(state: GameState): { valid: boolean; errors: string[] } {
    return validateGameState(state);
  }

  getStateDiff(oldState: GameState, newState: GameState): any {
    return computeGameStateDiff(oldState, newState);
  }

  async getEventsSince(
    gameId: string,
    sinceSequence: number,
    viewerId?: string,
  ): Promise<(GameEvent & { playerId: string | null })[]> {
    const journalOrder = [
      { sequenceNumber: 'asc' },
      { timestamp: 'asc' },
      { id: 'asc' },
    ] as const;
    let actions = await this.prisma.gameAction.findMany({
      where: { gameId, sequenceNumber: { gt: sinceSequence } },
      orderBy: [...journalOrder],
      take: JOURNAL_PAGE_SIZE,
    });
    if (actions.length === JOURNAL_PAGE_SIZE) {
      const boundarySeq = actions[actions.length - 1].sequenceNumber;
      const boundary = await this.prisma.gameAction.findMany({
        where: { gameId, sequenceNumber: boundarySeq },
        orderBy: [...journalOrder],
      });
      actions = [
        ...actions.filter((a) => a.sequenceNumber < boundarySeq),
        ...boundary,
      ];
    }
    actions.sort(compareJournalRows);
    return mapJournalActionsToEvents(actions, viewerId);
  }
}
