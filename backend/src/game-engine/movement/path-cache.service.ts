/**
 * Pathfinding Cache Service
 *
 * Кеширует результаты поиска путей для предотвращения
 * повторных вычислений BFS/A*.
 *
 * Проблема: BFS выполняется на каждой валидации перемещения
 * Решение: Кешируем доступные позиции для каждого бойца
 */

import { Injectable, Logger, OnModuleDestroy, Optional } from '@nestjs/common';
import { Position } from '../models';
import { MetricsService } from '../../metrics/metrics.service';

/**
 * Запись кеша путей
 */
export interface PathCacheEntry {
  readonly from: Position;
  readonly validPositions: readonly Position[];
  readonly timestamp: number;
}

/**
 * Ключ кеша для бойца
 */
interface PathCacheKey {
  fighterId: string;
  from: Position;
  maxDistance: number;
  // Опционально: хеш состояния доски для инвалидации
  boardHash?: string;
}

@Injectable()
export class PathfindingCacheService implements OnModuleDestroy {
  private readonly logger = new Logger(PathfindingCacheService.name);
  private readonly cache = new Map<string, PathCacheEntry>();
  private readonly TTL = 5000; // 5 секунд - состояние быстро меняется
  private readonly MAX_SIZE = 2000;
  private statsTimer: NodeJS.Timeout | null = null;

  // Статистика для метрик
  private hits = 0;
  private misses = 0;

  constructor(@Optional() private readonly metrics?: MetricsService) {
    // Периодическая отправка статистики в Prometheus и очистка просроченных записей
    if (metrics) {
      this.statsTimer = setInterval(() => {
        this.cleanup();
        this.reportStats();
      }, 60000);
      this.statsTimer.unref?.();
    }
  }

  onModuleDestroy(): void {
    if (this.statsTimer) {
      clearInterval(this.statsTimer);
      this.statsTimer = null;
    }
    this.cache.clear();
  }

  /**
   * Получить кешированные позиции
   */
  get(
    fighterId: string,
    from: Position,
    maxDistance: number,
    scopeKey: string = 'default',
  ): readonly Position[] | null {
    const key = this.cacheKey(fighterId, from, maxDistance, scopeKey);
    const entry = this.cache.get(key);

    if (!entry) {
      this.misses++;
      this.metrics?.incrementPathCacheOperation('pathfinding', 'miss');
      return null;
    }

    // Проверяем TTL
    if (Date.now() - entry.timestamp > this.TTL) {
      this.cache.delete(key);
      this.misses++;
      this.metrics?.incrementPathCacheOperation('pathfinding', 'miss');
      return null;
    }

    this.hits++;
    this.metrics?.incrementPathCacheOperation('pathfinding', 'hit');
    this.logger.debug(`Cache hit for path: ${key}`);
    return entry.validPositions;
  }

  /**
   * Сохранить позиции в кеш
   */
  set(
    fighterId: string,
    from: Position,
    maxDistance: number,
    validPositions: readonly Position[],
    scopeKey: string = 'default',
  ): void {
    const key = this.cacheKey(fighterId, from, maxDistance, scopeKey);

    if (this.cache.size >= this.MAX_SIZE) {
      this.cleanup();
      while (this.cache.size >= this.MAX_SIZE) {
        const oldest = this.cache.keys().next().value;
        if (oldest === undefined) break;
        this.cache.delete(oldest);
      }
    }

    this.cache.set(key, {
      from,
      validPositions,
      timestamp: Date.now(),
    });

    this.metrics?.setPathCacheSize('pathfinding', this.cache.size);
    this.logger.debug(`Cached path for ${key}`);
  }

  /**
   * Инвалидировать весь кеш для бойца
   */
  invalidate(fighterId: string, scopeKey?: string): void {
    let count = 0;
    for (const key of this.cache.keys()) {
      const matches = scopeKey
        ? key.startsWith(`${scopeKey}:${fighterId}:`)
        : key.includes(`:${fighterId}:`) || key.startsWith(`${fighterId}:`);
      if (matches) {
        this.cache.delete(key);
        count++;
      }
    }
    this.metrics?.incrementPathCacheOperation('pathfinding', 'invalidate');
    this.metrics?.setPathCacheSize('pathfinding', this.cache.size);
    this.logger.debug(`Invalidated ${count} cache entries for fighter ${fighterId}`);
  }

  /**
   * Инвалидировать весь кеш
   */
  invalidateAll(): void {
    const count = this.cache.size;
    this.cache.clear();
    this.metrics?.incrementPathCacheOperation('pathfinding', 'invalidate');
    this.metrics?.setPathCacheSize('pathfinding', 0);
    this.logger.debug(`Invalidated all ${count} cache entries`);
  }

  /**
   * Очистить устаревшие записи
   */
  cleanup(): number {
    const now = Date.now();
    let cleaned = 0;

    for (const [key, entry] of this.cache.entries()) {
      if (now - entry.timestamp > this.TTL) {
        this.cache.delete(key);
        cleaned++;
      }
    }

    if (cleaned > 0) {
      this.metrics?.setPathCacheSize('pathfinding', this.cache.size);
      this.logger.debug(`Cleaned up ${cleaned} expired cache entries`);
    }

    return cleaned;
  }

  /**
   * Получить статистику кеша
   */
  getStats(): { size: number; keys: string[]; hits: number; misses: number; hitRate: number } {
    const total = this.hits + this.misses;
    return {
      size: this.cache.size,
      keys: Array.from(this.cache.keys()),
      hits: this.hits,
      misses: this.misses,
      hitRate: total > 0 ? this.hits / total : 0,
    };
  }

  /**
   * Отправить статистику в Prometheus
   */
  private reportStats(): void {
    const stats = this.getStats();
    this.metrics?.setPathCacheSize('pathfinding', stats.size);
    this.logger.debug(
      `Pathfinding cache stats: size=${stats.size}, hits=${stats.hits}, misses=${stats.misses}, hitRate=${(stats.hitRate * 100).toFixed(1)}%`,
    );
  }

  /**
   * Создать ключ кеша (включает scopeKey: gameId/boardHash для изоляции матчей)
   */
  private cacheKey(
    fighterId: string,
    from: Position,
    maxDistance: number,
    scopeKey: string = 'default',
  ): string {
    return `${scopeKey}:${fighterId}:${from.x}:${from.y}:${maxDistance}`;
  }
}
