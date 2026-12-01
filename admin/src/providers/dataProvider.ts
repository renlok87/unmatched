import type { DataProvider } from '@refinedev/core';
import { client, gql } from './client';
import { GRAPHQL_URL } from './graphqlConfig';
import { auditLogsResource } from './resources/auditLogs';
import { boardsResource } from './resources/boards';
import { cardsResource } from './resources/cards';
import { gamesResource } from './resources/games';
import { heroesResource } from './resources/heroes';
import { matchmakingResource } from './resources/matchmaking';
import { resolveRecordId, type ResourceHandler } from './resources/types';
import { usersResource } from './resources/users';

// Re-export canonical GraphQL DTO aliases for backward compatibility across admin pages
export type {
  AdminBoardDetail,
  AdminBoardListItem,
  AdminCardListItem,
  AdminGameListItem,
  AdminHeroDetail,
  AdminHeroListItem,
  AdminUserListItem,
  AuditLogItem,
  MatchmakingQueueItem,
} from '../types/graphql';

export { client, gql };

const RESOURCE_HANDLERS: Record<string, ResourceHandler> = {
  heroes: heroesResource,
  cards: cardsResource,
  boards: boardsResource,
  users: usersResource,
  games: gamesResource,
  auditLogs: auditLogsResource,
  matchmakingQueue: matchmakingResource,
};

function requireHandler(resource: string): ResourceHandler {
  const handler = RESOURCE_HANDLERS[resource];
  if (!handler) {
    throw new Error(`No dataProvider handler found for resource: ${resource}`);
  }
  return handler;
}

export const dataProvider: DataProvider = {
  getList: async ({ resource, pagination, filters, sorters }) => {
    const handler = RESOURCE_HANDLERS[resource];
    if (!handler) {
      throw new Error(`No getList query found for resource: ${resource}`);
    }
    try {
      const { items, total } = await handler.getList(client, { pagination, filters, sorters });
      return { data: items as never[], total };
    } catch (error) {
      console.error('[dataProvider] GraphQL error:', error);
      throw error;
    }
  },

  getOne: async ({ resource, id, meta }) => {
    const handler = requireHandler(resource);
    if (!handler.getOne) {
      throw new Error(`No getOne query found for resource: ${resource}`);
    }
    const actualId = resolveRecordId(id, meta as Record<string, unknown> | undefined);
    if (!actualId) {
      throw new Error(`No ID provided for resource: ${resource}`);
    }
    const record = await handler.getOne(client, String(actualId));
    return { data: record as never };
  },

  create: async ({ resource, variables }) => {
    const handler = requireHandler(resource);
    if (!handler.create) {
      throw new Error(`No create mutation found for resource: ${resource}`);
    }
    const record = await handler.create(client, (variables ?? {}) as Record<string, unknown>);
    return { data: record as never };
  },

  update: async ({ resource, id, variables, meta }) => {
    const handler = requireHandler(resource);
    if (!handler.update) {
      throw new Error(`No update mutation found for resource: ${resource}`);
    }
    const actualId = resolveRecordId(id, meta as Record<string, unknown> | undefined);
    if (!actualId) {
      throw new Error(`No ID provided for update resource: ${resource}`);
    }
    const record = await handler.update(client, String(actualId), (variables ?? {}) as Record<string, unknown>);
    return { data: record as never };
  },

  deleteOne: async ({ resource, id, meta }) => {
    const handler = requireHandler(resource);
    if (!handler.deleteOne) {
      throw new Error(`No delete mutation found for resource: ${resource}`);
    }
    const actualId = resolveRecordId(id, meta as Record<string, unknown> | undefined);
    if (!actualId) {
      throw new Error(`No ID provided for delete resource: ${resource}`);
    }
    await handler.deleteOne(client, String(actualId));
    return { data: { id: actualId } as never };
  },

  getApiUrl: () => GRAPHQL_URL,
};
