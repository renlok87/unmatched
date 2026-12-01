import { gql, type TypedDocumentNode } from 'urql';
import type {
  BanUserMutation,
  GetUserQuery,
  GetUsersListQuery,
  IdVariables,
  ListQueryVariables,
  UnbanUserMutation,
  UpdateUserInput,
  UpdateUserMutation,
  UpdateVariables,
} from '../../types/graphql';
import { buildListVariables, runMutation, runQuery, type ResourceHandler } from './types';

export const GET_USERS_LIST: TypedDocumentNode<GetUsersListQuery, ListQueryVariables> = gql`
  query GetUsersList($page: Int!, $limit: Int!, $search: String, $sortBy: String, $sortOrder: String) {
    userList(page: $page, limit: $limit, search: $search, sortBy: $sortBy, sortOrder: $sortOrder) {
      users {
        id
        username
        email
        avatar
        role
        createdAt
        emailVerified
        stats {
          gamesPlayed
          gamesWon
          currentElo
        }
      }
      total
    }
  }
`;

export const GET_USER: TypedDocumentNode<GetUserQuery, IdVariables> = gql`
  query GetUser($id: String!) {
    adminUser(id: $id) {
      id
      username
      email
      avatar
      role
      createdAt
      updatedAt
      deletedAt
      emailVerified
      stats {
        gamesPlayed
        gamesWon
        currentElo
      }
    }
  }
`;

export const UPDATE_USER: TypedDocumentNode<UpdateUserMutation, UpdateVariables<UpdateUserInput>> = gql`
  mutation UpdateUser($id: String!, $input: UpdateUserInput!) {
    updateUser(id: $id, input: $input) {
      id
      username
      email
      role
    }
  }
`;

export const BAN_USER: TypedDocumentNode<BanUserMutation, IdVariables> = gql`
  mutation BanUser($id: String!) {
    banUser(id: $id)
  }
`;

export const UNBAN_USER: TypedDocumentNode<UnbanUserMutation, IdVariables> = gql`
  mutation UnbanUser($id: String!) {
    unbanUser(id: $id)
  }
`;

export const usersResource: ResourceHandler = {
  getList: async (client, params) => {
    const vars = buildListVariables(params, true);
    const data = await runQuery(client, GET_USERS_LIST, { ...vars });
    return {
      items: data?.userList.users ?? [],
      total: data?.userList.total ?? 0,
    };
  },
  getOne: async (client, id) => {
    const data = await runQuery(client, GET_USER, { id });
    return data?.adminUser;
  },
  update: async (client, id, input) => {
    const data = await runMutation(client, UPDATE_USER, { id, input: input as UpdateUserInput });
    return data?.updateUser;
  },
};
