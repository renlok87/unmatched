import { gql, type TypedDocumentNode } from 'urql';
import type {
  CreateBoardInput,
  CreateBoardMutation,
  CreateVariables,
  DeleteBoardMutation,
  GetBoardQuery,
  GetBoardsListQuery,
  IdVariables,
  ListQueryVariables,
  UpdateBoardInput,
  UpdateBoardMutation,
  UpdateVariables,
} from '../../types/graphql';
import { buildListVariables, runMutation, runQuery, type ResourceHandler } from './types';

export const GET_BOARDS_LIST: TypedDocumentNode<GetBoardsListQuery, ListQueryVariables> = gql`
  query GetBoardsList($page: Int!, $limit: Int!, $search: String, $sortBy: String, $sortOrder: String) {
    boardList(page: $page, limit: $limit, search: $search, sortBy: $sortBy, sortOrder: $sortOrder) {
      items {
        id
        name
        nameEn
        nameRu
        set
        width
        height
        imageUrl
        imageUrlDark
        createdAt
      }
      total
    }
  }
`;

export const GET_BOARD: TypedDocumentNode<GetBoardQuery, IdVariables> = gql`
  query GetBoard($id: String!) {
    adminBoard(id: $id) {
      id
      name
      nameEn
      nameRu
      set
      width
      height
      cells
      features
      imageUrl
      imageUrlDark
      createdAt
      updatedAt
    }
  }
`;

export const CREATE_BOARD: TypedDocumentNode<CreateBoardMutation, CreateVariables<CreateBoardInput>> = gql`
  mutation CreateBoard($input: CreateBoardInput!) {
    createBoard(input: $input) {
      id
      name
      nameEn
      nameRu
      set
      width
      height
      imageUrl
      imageUrlDark
      createdAt
    }
  }
`;

export const UPDATE_BOARD: TypedDocumentNode<UpdateBoardMutation, UpdateVariables<UpdateBoardInput>> = gql`
  mutation UpdateBoard($id: String!, $input: UpdateBoardInput!) {
    updateBoard(id: $id, input: $input) {
      id
      name
      nameEn
      nameRu
      set
      width
      height
      imageUrl
      imageUrlDark
      createdAt
    }
  }
`;

export const DELETE_BOARD: TypedDocumentNode<DeleteBoardMutation, IdVariables> = gql`
  mutation DeleteBoard($id: String!) {
    deleteBoard(id: $id)
  }
`;

export const boardsResource: ResourceHandler = {
  getList: async (client, params) => {
    const vars = buildListVariables(params, true);
    const data = await runQuery(client, GET_BOARDS_LIST, { ...vars });
    return {
      items: data?.boardList.items ?? [],
      total: data?.boardList.total ?? 0,
    };
  },
  getOne: async (client, id) => {
    const data = await runQuery(client, GET_BOARD, { id });
    return data?.adminBoard;
  },
  create: async (client, input) => {
    const data = await runMutation(client, CREATE_BOARD, { input: input as unknown as CreateBoardInput });
    return data?.createBoard;
  },
  update: async (client, id, input) => {
    const data = await runMutation(client, UPDATE_BOARD, { id, input: input as UpdateBoardInput });
    return data?.updateBoard;
  },
  deleteOne: async (client, id) => {
    await runMutation(client, DELETE_BOARD, { id });
  },
};
