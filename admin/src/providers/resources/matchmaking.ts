import { gql, type TypedDocumentNode } from 'urql';
import type { GetMatchmakingQueueQuery } from '../../types/graphql';
import { runQuery, type ResourceHandler } from './types';

export const GET_MATCHMAKING_QUEUE: TypedDocumentNode<GetMatchmakingQueueQuery, Record<string, never>> = gql`
  query GetMatchmakingQueue {
    matchmakingQueue {
      items {
        id
        userId
        username
        avatar
        mode
        elo
        joinedAt
        position
      }
      total
      activeQueues
    }
  }
`;

export const matchmakingResource: ResourceHandler = {
  getList: async (client) => {
    const data = await runQuery(client, GET_MATCHMAKING_QUEUE, {});
    return {
      items: data?.matchmakingQueue.items ?? [],
      total: data?.matchmakingQueue.total ?? 0,
    };
  },
};
