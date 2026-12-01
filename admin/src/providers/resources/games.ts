import { gql, type TypedDocumentNode } from 'urql';
import type {
  CleanupGamesInput,
  CleanupGamesMutation,
  GetGameQuery,
  GetGamesListQuery,
  IdVariables,
  ListQueryVariables,
} from '../../types/graphql';
import { buildListVariables, runQuery, type ResourceHandler } from './types';

export const GET_GAMES_LIST: TypedDocumentNode<GetGamesListQuery, ListQueryVariables> = gql`
  query GetGamesList($page: Int!, $limit: Int!, $search: String, $sortBy: String, $sortOrder: String) {
    gameList(page: $page, limit: $limit, search: $search, sortBy: $sortBy, sortOrder: $sortOrder) {
      items {
        id
        code
        mode
        status
        createdAt
        boardId
        boardName
        gamePlayers {
          username
          avatar
        }
      }
      total
    }
  }
`;

export const GET_GAME: TypedDocumentNode<GetGameQuery, IdVariables> = gql`
  query GetGame($id: String!) {
    adminGame(id: $id) {
      id
      code
      mode
      status
      createdAt
      startedAt
      finishedAt
      boardId
      boardName
      gamePlayers {
        id
        playerId
        heroId
        status
        username
        avatar
      }
    }
  }
`;

export const CLEANUP_GAMES: TypedDocumentNode<CleanupGamesMutation, { input?: CleanupGamesInput }> = gql`
  mutation CleanupGames($input: CleanupGamesInput) {
    cleanupGames(input: $input) {
      deleted
      aborted
    }
  }
`;

export const gamesResource: ResourceHandler = {
  getList: async (client, params) => {
    const vars = buildListVariables(params, true);
    const data = await runQuery(client, GET_GAMES_LIST, { ...vars });
    return {
      items: data?.gameList.items ?? [],
      total: data?.gameList.total ?? 0,
    };
  },
  getOne: async (client, id) => {
    const data = await runQuery(client, GET_GAME, { id });
    return data?.adminGame;
  },
};
