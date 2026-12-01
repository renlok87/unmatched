import { Injectable, Logger, OnModuleInit, OnModuleDestroy } from '@nestjs/common';
import { ConfigService } from '@nestjs/config';
import { randomUUID } from 'crypto';
import Redis from 'ioredis';

export interface Lock {
  key: string;
  token: string;
}

const RELEASE_LOCK_LUA = `
if redis.call("get", KEYS[1]) == ARGV[1] then
  return redis.call("del", KEYS[1])
else
  return 0
end
`;

@Injectable()
export class RedisService implements OnModuleInit, OnModuleDestroy {
  private readonly logger = new Logger(RedisService.name);
  private client: Redis | null = null;
  private publisher: Redis | null = null;
  private subscriber: Redis | null = null;
  private connected = false;
  private readonly channelListeners = new Map<string, Set<(message: string) => void>>();

  constructor(private configService: ConfigService) {}

  async onModuleInit() {
    const host =
      this.configService.get<string>('REDIS_HOST') ||
      this.configService.get<string>('redis.host') ||
      'localhost';
    const port =
      this.configService.get<number>('REDIS_PORT') ||
      this.configService.get<number>('redis.port') ||
      6379;
    const password =
      this.configService.get<string>('REDIS_PASSWORD') ||
      this.configService.get<string>('redis.password');

    const isTest = process.env.NODE_ENV === 'test';
    const redisOptions = {
      host,
      port,
      password: password || undefined,
      connectTimeout: 2000,
      maxRetriesPerRequest: null as any,
      retryStrategy: (times: number): number | null => {
        if (isTest) return null;
        return Math.min(times * 200, 5000);
      },
      lazyConnect: true,
    };

    try {
      this.client = new Redis(redisOptions);
      this.publisher = new Redis(redisOptions);
      this.subscriber = new Redis(redisOptions);

      this.client.on('ready', () => {
        this.connected = true;
      });
      this.client.on('close', () => {
        this.connected = false;
      });
      this.client.on('end', () => {
        this.connected = false;
      });
      this.client.on('error', (err) => {
        this.logger.warn(`Redis client error: ${err.message}`);
      });
      this.publisher.on('error', (err) => {
        this.logger.warn(`Redis publisher error: ${err.message}`);
      });
      this.subscriber.on('error', (err) => {
        this.logger.warn(`Redis subscriber error: ${err.message}`);
      });
      // Single dispatcher listener prevents duplicate callbacks and listener leaks across subscribes.
      this.subscriber.on('message', (channel: string, message: string) => {
        const listeners = this.channelListeners.get(channel);
        if (!listeners || listeners.size === 0) return;
        for (const cb of listeners) {
          try {
            cb(message);
          } catch (err) {
            this.logger.warn(`Redis subscriber callback failed for ${channel}: ${(err as Error)?.message}`);
          }
        }
      });

      let connectTimer: NodeJS.Timeout | undefined;
      try {
        await Promise.race([
          Promise.all([
            this.client.connect().then(() => {
              this.logger.log('Redis client connected');
              this.connected = true;
            }),
            this.publisher.connect().then(() => {
              this.logger.log('Redis publisher connected');
            }),
            this.subscriber.connect().then(() => {
              this.logger.log('Redis subscriber connected');
            }),
          ]),
          new Promise<void>((_, reject) => {
            connectTimer = setTimeout(() => reject(new Error('Redis connection timeout')), 2000);
            connectTimer.unref?.();
          }),
        ]);
      } finally {
        if (connectTimer) clearTimeout(connectTimer);
      }
    } catch (error) {
      this.logger.warn('Redis connection failed or timed out. Starting without Redis.');
      this.client?.disconnect();
      this.publisher?.disconnect();
      this.subscriber?.disconnect();
      this.client = null;
      this.publisher = null;
      this.subscriber = null;
      this.connected = false;
    }
  }

  async onModuleDestroy() {
    this.channelListeners.clear();
    const closeQuietly = async (conn: Redis | null) => {
      if (!conn) return;
      try {
        await conn.quit();
      } catch {
        conn.disconnect();
      }
    };
    await Promise.all([
      closeQuietly(this.client),
      closeQuietly(this.publisher),
      closeQuietly(this.subscriber),
    ]);
    this.connected = false;
    this.logger.log('Redis connections closed');
  }

  isConnected(): boolean {
    return this.client !== null && this.connected;
  }

  getClient(): Redis | null {
    return this.client;
  }

  async setNxPx(key: string, value: string, ttlMs: number): Promise<boolean> {
    if (!this.client) return false;
    const res = await this.client.set(key, value, 'PX', ttlMs, 'NX');
    return res === 'OK';
  }

  async evalScript(
    script: string,
    numKeys: number,
    ...args: (string | number)[]
  ): Promise<unknown> {
    if (!this.client) return null;
    return this.client.eval(script, numKeys, ...args);
  }

  async pttl(key: string): Promise<number> {
    if (!this.client) return -2;
    return this.client.pttl(key);
  }

  private ensureConnected() {
    if (!this.client || !this.connected) {
      throw new Error('Redis is not connected');
    }
  }

  async get(key: string): Promise<string | null> {
    if (!this.client) return null;
    return this.client.get(key);
  }

  async set(key: string, value: string): Promise<'OK' | null> {
    if (!this.client) return null;
    return this.client.set(key, value);
  }

  async setex(key: string, seconds: number, value: string): Promise<'OK' | null> {
    if (!this.client) return null;
    return this.client.setex(key, seconds, value);
  }

  async del(key: string): Promise<number> {
    if (!this.client) return 0;
    return this.client.del(key);
  }

  async exists(key: string): Promise<number> {
    if (!this.client) return 0;
    return this.client.exists(key);
  }

  async expire(key: string, seconds: number): Promise<number> {
    if (!this.client) return 0;
    return this.client.expire(key, seconds);
  }

  async getJson<T = any>(key: string): Promise<T | null> {
    const value = await this.get(key);
    if (!value) return null;
    try {
      return JSON.parse(value) as T;
    } catch {
      return null;
    }
  }

  async setJson(key: string, value: any): Promise<'OK' | null> {
    return this.set(key, JSON.stringify(value));
  }

  async setJsonex(key: string, seconds: number, value: any): Promise<'OK' | null> {
    return this.setex(key, seconds, JSON.stringify(value));
  }

  async getOrSet<T>(
    key: string,
    factory: () => Promise<T>,
    ttl: number,
    lockTtl: number = 5000,
    maxRetries: number = 20,
  ): Promise<T> {
    if (!this.client || !this.connected) {
      return factory();
    }

    for (let attempt = 0; attempt <= maxRetries; attempt++) {
      const cached = await this.getJson<T>(key);
      if (cached !== null) {
        return cached;
      }

      const lockKey = `lock:${key}`;
      const lock = await this.acquireLock(lockKey, lockTtl);

      if (lock) {
        try {
          const doubleCheck = await this.getJson<T>(key);
          if (doubleCheck !== null) {
            return doubleCheck;
          }

          const value = await factory();
          await this.setJsonex(key, ttl, value);

          return value;
        } finally {
          await this.releaseLock(lock);
        }
      }

      if (!this.client || !this.connected) {
        return factory();
      }
      await this.sleep(100);
    }

    const cachedAfterWait = await this.getJson<T>(key);
    if (cachedAfterWait !== null) {
      return cachedAfterWait;
    }
    return factory();
  }

  private sleep(ms: number): Promise<void> {
    return new Promise((resolve) => setTimeout(resolve, ms));
  }

  async publish(channel: string, message: any): Promise<number> {
    if (!this.publisher) return 0;
    const messageStr = typeof message === 'string' ? message : JSON.stringify(message);
    return this.publisher.publish(channel, messageStr);
  }

  async subscribe(channel: string, callback: (message: string) => void): Promise<void> {
    if (!this.subscriber) return;
    let listeners = this.channelListeners.get(channel);
    const needSubscribe = !listeners || listeners.size === 0;
    if (!listeners) {
      listeners = new Set();
      this.channelListeners.set(channel, listeners);
    }
    listeners.add(callback);
    if (needSubscribe) {
      await this.subscriber.subscribe(channel);
    }
  }

  async unsubscribe(channel: string, callback?: (message: string) => void): Promise<void> {
    const listeners = this.channelListeners.get(channel);
    if (listeners) {
      if (callback) {
        listeners.delete(callback);
      } else {
        listeners.clear();
      }
      if (listeners.size === 0) {
        this.channelListeners.delete(channel);
      }
    }
    if (!this.subscriber) return;
    if (!this.channelListeners.has(channel)) {
      await this.subscriber.unsubscribe(channel);
    }
  }

  async acquireLock(lockKey: string, ttl: number = 10000): Promise<Lock | null> {
    if (!this.client) return null;
    const token = `${Date.now()}-${randomUUID()}`;
    const acquired = await this.client.set(lockKey, token, 'PX', ttl, 'NX');

    if (acquired === 'OK') {
      return { key: lockKey, token };
    }

    return null;
  }

  async releaseLock(lock: Lock): Promise<void> {
    if (!this.client || !lock?.key || !lock?.token) return;
    await this.client.eval(RELEASE_LOCK_LUA, 1, lock.key, lock.token);
  }

  async withLock<T>(lockKey: string, fn: () => Promise<T>, ttl: number = 10000): Promise<T> {
    const lock = await this.acquireLock(lockKey, ttl);

    if (!lock) {
      throw new Error(`Could not acquire lock: ${lockKey}`);
    }

    try {
      return await fn();
    } finally {
      await this.releaseLock(lock);
    }
  }

  async zadd(key: string, score: string | number, member: string): Promise<number> {
    if (!this.client) return 0;
    return this.client.zadd(key, score, member);
  }

  async zrem(key: string, member: string): Promise<number> {
    if (!this.client) return 0;
    return this.client.zrem(key, member);
  }

  async zremMany(key: string, ...members: string[]): Promise<number> {
    if (!this.client || members.length === 0) return 0;
    return this.client.zrem(key, ...members);
  }

  async zrange(key: string, start: number, stop: number, withScores = false): Promise<string[]> {
    if (!this.client) return [];
    if (withScores) {
      return this.client.zrange(key, start, stop, 'WITHSCORES');
    }
    return this.client.zrange(key, start, stop);
  }

  async zrangebyscore(
    key: string,
    min: number,
    max: number,
    withScores = false,
  ): Promise<string[]> {
    if (!this.client) return [];
    if (withScores) {
      return this.client.zrangebyscore(key, min, max, 'WITHSCORES');
    }
    return this.client.zrangebyscore(key, min, max);
  }

  async zcard(key: string): Promise<number> {
    if (!this.client) return 0;
    return this.client.zcard(key);
  }

  async zscore(key: string, member: string): Promise<number | null> {
    if (!this.client) return null;
    const score = await this.client.zscore(key, member);
    return score ? parseFloat(score) : null;
  }

  async zrevrange(key: string, start: number, stop: number, withScores = false): Promise<string[]> {
    if (!this.client) return [];
    if (withScores) {
      return this.client.zrevrange(key, start, stop, 'WITHSCORES');
    }
    return this.client.zrevrange(key, start, stop);
  }

  async zrevrank(key: string, member: string): Promise<number | null> {
    if (!this.client) return null;
    return this.client.zrevrank(key, member);
  }

  async zrank(key: string, member: string): Promise<number | null> {
    if (!this.client) return null;
    return this.client.zrank(key, member);
  }

  multi() {
    if (!this.client) return null;
    return this.client.multi();
  }

  async hset(key: string, field: string | Record<string, string>, value?: string): Promise<number> {
    if (!this.client) return 0;
    if (typeof field === 'string' && value !== undefined) {
      return this.client.hset(key, field, value);
    } else if (typeof field === 'object') {
      return this.client.hset(key, field);
    }
    return 0;
  }

  async hgetall(key: string): Promise<Record<string, string>> {
    if (!this.client) return {};
    return this.client.hgetall(key);
  }

  async hget(key: string, field: string): Promise<string | null> {
    if (!this.client) return null;
    return this.client.hget(key, field);
  }

  async sadd(key: string, ...members: string[]): Promise<number> {
    if (!this.client) return 0;
    return this.client.sadd(key, ...members);
  }

  async srem(key: string, ...members: string[]): Promise<number> {
    if (!this.client) return 0;
    return this.client.srem(key, ...members);
  }

  async smembers(key: string): Promise<string[]> {
    if (!this.client) return [];
    return this.client.smembers(key);
  }

  async sismember(key: string, member: string): Promise<number> {
    if (!this.client) return 0;
    return this.client.sismember(key, member);
  }

  async addToBlacklist(token: string, ttl: number): Promise<void> {
    await this.setex(`blacklist:${token}`, ttl, '1');
  }

  async isBlacklisted(token: string): Promise<boolean> {
    return (await this.exists(`blacklist:${token}`)) === 1;
  }

  async getUserFromCache(userId: string): Promise<any | null> {
    return this.getJson(`user:${userId}`);
  }

  async cacheUser(userId: string, user: any, ttl: number = 300): Promise<void> {
    await this.setJsonex(`user:${userId}`, ttl, user);
  }

  async invalidateUserCache(userId: string): Promise<void> {
    await this.del(`user:${userId}`);
  }

  async setUserBanned(userId: string, bannedAtMs: number = Date.now()): Promise<void> {
    await this.set(`user:banned:${userId}`, String(bannedAtMs));
  }

  async clearUserBanned(userId: string): Promise<void> {
    await this.del(`user:banned:${userId}`);
  }

  async getUserBannedAt(userId: string): Promise<number | null> {
    const raw = await this.get(`user:banned:${userId}`);
    if (!raw) return null;
    const parsed = Number(raw);
    return Number.isFinite(parsed) ? parsed : null;
  }

  async ping(): Promise<string> {
    if (!this.client || !this.connected) {
      throw new Error('Redis is not connected');
    }
    return this.client.ping();
  }

  async flushDb(): Promise<'OK'> {
    if (!this.client || process.env.NODE_ENV === 'production') {
      throw new Error('Cannot flush database in production!');
    }
    return this.client.flushdb();
  }
}