import type { PrismaService } from '../../database/prisma.service';
import type { RedisService } from '../../redis';
import type { ContentDbService } from '../../content/content-db.service';
import type { QueueManagerService } from '../../matchmaking/services/queue-manager.service';

export const HERO_JSON_FIELDS = [
  'ability',
  'deckCards',
  'properties',
  'sidekicks',
  'additionalMinis',
];
export const CARD_JSON_FIELDS = ['effects'];
export const BOARD_JSON_FIELDS = ['cells', 'features'];

export const HERO_SORT_FIELDS = [
  'createdAt',
  'updatedAt',
  'name',
  'nameEn',
  'nameRu',
  'set',
  'health',
  'fighterType',
  'movement',
];
export const CARD_SORT_FIELDS = [
  'createdAt',
  'updatedAt',
  'name',
  'nameEn',
  'nameRu',
  'cardType',
  'subType',
  'attackValue',
  'defenseValue',
  'boostValue',
  'count',
];
export const BOARD_SORT_FIELDS = [
  'createdAt',
  'updatedAt',
  'name',
  'nameEn',
  'nameRu',
  'set',
  'width',
  'height',
];
export const USER_SORT_FIELDS = [
  'createdAt',
  'updatedAt',
  'username',
  'email',
  'role',
];
export const GAME_SORT_FIELDS = ['createdAt', 'status', 'code', 'mode'];

export interface AdminHelperDeps {
  readonly prisma: PrismaService;
  readonly queueManager: QueueManagerService;
  readonly redis?: RedisService;
  readonly contentDb?: ContentDbService;
}

export function clampPagination(
  rawPage: number = 1,
  rawLimit: number = 20,
  maxLimit: number = 100,
): { page: number; limit: number } {
  const page = Number.isFinite(rawPage) ? Math.max(1, Math.trunc(rawPage)) : 1;
  const limit = Number.isFinite(rawLimit)
    ? Math.min(maxLimit, Math.max(1, Math.trunc(rawLimit)))
    : 20;
  return { page, limit };
}

export async function invalidateContentCache(deps: AdminHelperDeps): Promise<void> {
  if (deps.contentDb) {
    await deps.contentDb.clearCache();
  }
}

export function serializeJsonFields<T extends Record<string, any>>(
  entity: T,
  fields: string[],
): T {
  const result: Record<string, any> = { ...entity };
  for (const field of fields) {
    if (!(field in result)) continue;
    const value = result[field];
    if (value === null || value === undefined) {
      result[field] = null;
    } else if (typeof value !== 'string') {
      result[field] = JSON.stringify(value);
    }
  }
  return result as T;
}

export function serializeCard<T extends Record<string, any>>(card: T): T {
  return serializeJsonFields(card, CARD_JSON_FIELDS);
}

export function serializeHero<T extends Record<string, any>>(hero: T): T {
  const result: Record<string, any> = serializeJsonFields(hero, HERO_JSON_FIELDS);
  if (Array.isArray(result.cards)) {
    result.cards = result.cards.map((card: Record<string, any>) => serializeCard(card));
  }
  return result as T;
}

export function serializeBoard<T extends Record<string, any>>(board: T): T {
  return serializeJsonFields(board, BOARD_JSON_FIELDS);
}

export function safeSort(
  sortBy: string | undefined,
  allowed: string[],
  fallback = 'createdAt',
): string {
  return sortBy && allowed.includes(sortBy) ? sortBy : fallback;
}

export function buildOrderBy(
  sortBy: string | undefined,
  sortOrder: 'asc' | 'desc' | undefined,
  allowed: string[],
): Record<string, 'asc' | 'desc'> {
  if (!sortBy) {
    return { createdAt: 'desc' };
  }
  return {
    [safeSort(sortBy, allowed)]: sortOrder === 'desc' ? 'desc' : 'asc',
  };
}
