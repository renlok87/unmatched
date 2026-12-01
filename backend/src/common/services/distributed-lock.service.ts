/**
 * DistributedLockService - сервис распределённых блокировок
 *
 * Обеспечивает безопасную одновременную работу с состоянием игры
 * за счёт распределённых блокировок на базе Redis.
 *
 * TTL увеличен до 10 сек для защиты от GC pause и других задержек.
 */

import { Injectable, Logger } from '@nestjs/common';
import { RedisService } from '../../redis/redis.service';

/**
 * Типизированная ошибка конкурентного захвата распределённой блокировки.
 * Отличает штатную конкуренцию за лок игры от необработанных системных сбоев.
 */
export class LockAcquisitionError extends Error {
  readonly lockKey: string;

  constructor(key: string) {
    super(`Could not acquire lock: ${key}`);
    this.name = 'LockAcquisitionError';
    this.lockKey = key;
    Object.setPrototypeOf(this, new.target.prototype);
  }
}

/**
 * Распределённая блокировка
 */
export interface DistributedLock {
  key: string;
  token: string;
  acquiredAt: number;
  ttl: number;
}

/**
 * Опции приобретения блокировки
 */
export interface AcquireLockOptions {
  ttl?: number; // TTL в мс (дефолт 10000)
  retryCount?: number; // Количество попыток (дефолт 0 - без повторов)
  retryDelay?: number; // Задержка между попытками в мс (дефолт 100)
}

/**
 * Результат попытки приобретения блокировки
 */
export interface AcquireResult {
  success: boolean;
  lock?: DistributedLock;
  attempt?: number;
}

/**
 * Статистика блокировок
 */
export interface LockStats {
  totalAcquired: number;
  totalReleased: number;
  totalExpired: number;
  totalFailed: number;
  currentActive: number;
  avgHoldTime: number;
}

@Injectable()
export class DistributedLockService {
  private readonly logger = new Logger(DistributedLockService.name);

  // Префикс для ключей блокировок
  private readonly LOCK_PREFIX = 'lock:';

  // Дефолтный TTL = 10 сек (защита от GC pause)
  private readonly DEFAULT_TTL = 10000;
  private readonly MAX_STATS_ENTRIES = 5000;

  // Статистика
  private stats: Map<string, LockStats> = new Map();
  private activeLocks: Map<string, DistributedLock> = new Map();

  constructor(private readonly redis: RedisService) {}

  private getRedisClient(): any | null {
    if (typeof (this.redis as any)?.getClient === 'function') {
      return (this.redis as any).getClient();
    }
    return (this.redis as any)?.client ?? null;
  }

  private normalizeStatsKey(key: string): string {
    return key.startsWith(this.LOCK_PREFIX) ? key.slice(this.LOCK_PREFIX.length) : key;
  }

  private evictExpiredActiveLocks(): void {
    const now = Date.now();
    for (const [lockKey, lock] of this.activeLocks.entries()) {
      if (now - lock.acquiredAt > lock.ttl) {
        this.activeLocks.delete(lockKey);
        this.updateStats(this.normalizeStatsKey(lockKey), 'expired');
      }
    }
  }

  /**
   * Приобрести блокировку игры
   *
   * @param gameId - ID игры
   * @param ttl - TTL в мс (дефолт 10000)
   * @returns Блокировка или null если не удалось получить
   */
  async acquireGameLock(
    gameId: string,
    ttl: number = this.DEFAULT_TTL,
  ): Promise<DistributedLock | null> {
    return this.acquireLock(`game:${gameId}`, ttl);
  }

  /**
   * Приобрести блокировку с опциями
   */
  async acquireLock(
    key: string,
    ttl: number = this.DEFAULT_TTL,
    options: AcquireLockOptions = {},
  ): Promise<DistributedLock | null> {
    const client = this.getRedisClient();
    const statsKey = this.normalizeStatsKey(key);
    const lockKey = this.getLockKey(statsKey);
    const token = this.generateToken();

    if (!client) {
      this.updateStats(statsKey, 'failed');
      this.logger.warn(`Redis client unavailable; cannot acquire lock: ${statsKey}`);
      return null;
    }

    this.evictExpiredActiveLocks();

    const tryAcquire = async (): Promise<DistributedLock | null> => {
      const acquiredAt = Date.now();
      const result = await client.set(lockKey, token, 'PX', ttl, 'NX');
      if (result !== 'OK') return null;

      const lock: DistributedLock = {
        key: lockKey,
        token,
        acquiredAt,
        ttl,
      };
      this.activeLocks.set(lockKey, lock);
      this.updateStats(statsKey, 'acquired');
      return lock;
    };

    const first = await tryAcquire();
    if (first) {
      this.logger.debug(`Acquired lock: ${statsKey} (token: ${token.slice(0, 8)}...)`);
      return first;
    }

    // Если указаны повторы - пытаемся несколько раз
    const retryCount = options.retryCount || 0;
    if (retryCount > 0) {
      const retryDelay = options.retryDelay || 100;

      for (let i = 0; i < retryCount; i++) {
        await this.sleep(retryDelay);

        const retryLock = await tryAcquire();
        if (retryLock) {
          this.logger.debug(`Acquired lock on attempt ${i + 1}: ${statsKey}`);
          return retryLock;
        }
      }
    }

    this.updateStats(statsKey, 'failed');
    this.logger.warn(`Failed to acquire lock: ${statsKey}`);
    return null;
  }

  /**
   * Освободить блокировку
   *
   * @param lock - Блокировка для освобождения
   */
  async releaseLock(lock: DistributedLock): Promise<void> {
    const statsKey = this.normalizeStatsKey(lock.key);
    const released = await this.releaseLockSafe(lock.key, lock.token);
    this.activeLocks.delete(lock.key);

    if (released) {
      this.updateStats(statsKey, 'released');
      this.logger.debug(`Released lock: ${lock.key}`);
    } else {
      this.logger.warn(`Lock already expired or released: ${lock.key}`);
      this.updateStats(statsKey, 'expired');
    }
  }

  /**
   * Безопасное освобождение блокировки (только если токен совпадает)
   * Использует Lua скрипт для атомарности
   */
  private async releaseLockSafe(key: string, token: string): Promise<boolean> {
    const client = this.getRedisClient();
    if (!client) return false;

    const luaScript = `
      if redis.call("get", KEYS[1]) == ARGV[1] then
        return redis.call("del", KEYS[1])
      else
        return 0
      end
    `;

    const result = await client.eval(luaScript, 1, key, token);

    return result === 1;
  }

  /**
   * Выполнить функцию под блокировкой
   *
   * @param gameId - ID игры
   * @param fn - Функция для выполнения
   * @returns Результат функции
   */
  async withLock<T>(gameId: string, fn: () => Promise<T>): Promise<T> {
    return this.withLockOptions(`game:${gameId}`, fn, { ttl: this.DEFAULT_TTL });
  }

  /**
   * Выполнить функцию под блокировкой с опциями
   */
  async withLockOptions<T>(
    key: string,
    fn: () => Promise<T>,
    options: AcquireLockOptions = {},
  ): Promise<T> {
    const lock = await this.acquireLock(key, options.ttl, options);

    if (!lock) {
      throw new LockAcquisitionError(key);
    }

    try {
      return await fn();
    } finally {
      await this.releaseLock(lock);
    }
  }

  /**
   * Проверить, заблокирована ли игра
   */
  async isGameLocked(gameId: string): Promise<boolean> {
    return this.isLocked(`game:${gameId}`);
  }

  /**
   * Проверить, заблокирован ли ключ
   */
  async isLocked(key: string): Promise<boolean> {
    const lockKey = this.getLockKey(key);
    const exists = await this.redis.exists(lockKey);
    return exists === 1;
  }

  /**
   * Продлить блокировку
   *
   * @param lock - Блокировка для продления
   * @param newTtl - Новый TTL в мс (опционально)
   * @returns true если успешно продлена
   */
  async extendLock(lock: DistributedLock, newTtl?: number): Promise<boolean> {
    const client = this.getRedisClient();
    if (!client) return false;
    const ttl = newTtl || lock.ttl;

    const luaScript = `
      if redis.call("get", KEYS[1]) == ARGV[1] then
        return redis.call("pexpire", KEYS[1], ARGV[2])
      else
        return 0
      end
    `;

    const result = await client.eval(luaScript, 1, lock.key, lock.token, ttl);

    if (result === 1) {
      lock.ttl = ttl;
      lock.acquiredAt = Date.now();
      this.logger.debug(`Extended lock: ${lock.key} by ${ttl}ms`);
      return true;
    }

    return false;
  }

  /**
   * Получить информацию о блокировке
   */
  async getLockInfo(
    key: string,
  ): Promise<{ locked: boolean; ttl?: number; token?: string } | null> {
    const client = this.getRedisClient();
    if (!client) {
      return { locked: false };
    }
    const lockKey = this.getLockKey(this.normalizeStatsKey(key));
    const exists = await this.redis.exists(lockKey);

    if (!exists) {
      return { locked: false };
    }

    const token = await this.redis.get(lockKey);
    const ttl = await client.pttl(lockKey);

    return {
      locked: true,
      token: token || undefined,
      ttl: ttl > 0 ? ttl : undefined,
    };
  }

  /**
   * Получить статистику по блокировкам
   */
  getStats(key?: string): LockStats | Map<string, LockStats> {
    if (key) {
      return (
        this.stats.get(key) || {
          totalAcquired: 0,
          totalReleased: 0,
          totalExpired: 0,
          totalFailed: 0,
          currentActive: 0,
          avgHoldTime: 0,
        }
      );
    }

    return this.stats;
  }

  /**
   * Сбросить статистику
   */
  resetStats(key?: string): void {
    if (key) {
      this.stats.delete(key);
    } else {
      this.stats.clear();
    }
  }

  /**
   * Принудительно освободить блокировку (для администрирования)
   */
  async forceRelease(key: string): Promise<boolean> {
    const lockKey = this.getLockKey(key);
    const result = await this.redis.del(lockKey);

    if (result > 0) {
      this.activeLocks.delete(lockKey);
      this.logger.warn(`Force released lock: ${key}`);
      return true;
    }

    return false;
  }

  /**
   * Получить все активные блокировки
   */
  getActiveLocks(): DistributedLock[] {
    this.evictExpiredActiveLocks();
    return Array.from(this.activeLocks.values());
  }

  /**
   * Сгенерировать уникальный токен для блокировки
   */
  private generateToken(): string {
    return `${Date.now()}-${Math.random().toString(36).slice(2)}-${process.pid || 'worker'}`;
  }

  /**
   * Получить полный ключ блокировки
   */
  private getLockKey(key: string): string {
    return key.startsWith(this.LOCK_PREFIX) ? key : `${this.LOCK_PREFIX}${key}`;
  }

  /**
   * Обновить статистику
   */
  private updateStats(key: string, action: 'acquired' | 'released' | 'expired' | 'failed'): void {
    const normalized = this.normalizeStatsKey(key);
    let stats = this.stats.get(normalized);
    if (!stats) {
      if (this.stats.size >= this.MAX_STATS_ENTRIES) {
        const oldestKey = this.stats.keys().next().value;
        if (oldestKey !== undefined) {
          this.stats.delete(oldestKey);
        }
      }
      stats = {
        totalAcquired: 0,
        totalReleased: 0,
        totalExpired: 0,
        totalFailed: 0,
        currentActive: 0,
        avgHoldTime: 0,
      };
      this.stats.set(normalized, stats);
    }

    switch (action) {
      case 'acquired':
        stats.totalAcquired++;
        stats.currentActive++;
        break;
      case 'released':
        stats.totalReleased++;
        stats.currentActive = Math.max(0, stats.currentActive - 1);
        break;
      case 'expired':
        stats.totalExpired++;
        stats.currentActive = Math.max(0, stats.currentActive - 1);
        break;
      case 'failed':
        stats.totalFailed++;
        break;
    }
  }

  /**
   * Задержка выполнения
   */
  private sleep(ms: number): Promise<void> {
    return new Promise((resolve) => setTimeout(resolve, ms));
  }
}
