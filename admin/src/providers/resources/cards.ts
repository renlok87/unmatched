import { gql, type TypedDocumentNode } from 'urql';
import type {
  CreateCardInput,
  CreateCardMutation,
  CreateVariables,
  DeleteCardMutation,
  GetCardQuery,
  GetCardsListQuery,
  IdVariables,
  ListQueryVariables,
  UpdateCardInput,
  UpdateCardMutation,
  UpdateVariables,
} from '../../types/graphql';
import { buildListVariables, runMutation, runQuery, type ResourceHandler } from './types';

export const GET_CARDS_LIST: TypedDocumentNode<GetCardsListQuery, ListQueryVariables> = gql`
  query GetCardsList($page: Int!, $limit: Int!, $search: String, $sortBy: String, $sortOrder: String) {
    cardList(page: $page, limit: $limit, search: $search, sortBy: $sortBy, sortOrder: $sortOrder) {
      items {
        id
        name
        nameEn
        nameRu
        cardType
        subType
        attackValue
        defenseValue
        boostValue
        bannerName
        count
        heroId
        imageUrl
        imageUrlRu
        createdAt
      }
      total
    }
  }
`;

export const GET_CARD: TypedDocumentNode<GetCardQuery, IdVariables> = gql`
  query GetCard($id: String!) {
    adminCard(id: $id) {
      id
      name
      nameEn
      nameRu
      cardType
      subType
      attackValue
      defenseValue
      boostValue
      bannerName
      effects
      text
      textEn
      textRu
      effectAfter
      effectDuring
      effectBoost
      effectImmediately
      effectOngoing
      heroId
      count
      imageUrl
      imageUrlRu
      createdAt
      updatedAt
    }
  }
`;

export const CREATE_CARD: TypedDocumentNode<CreateCardMutation, CreateVariables<CreateCardInput>> = gql`
  mutation CreateCard($input: CreateCardInput!) {
    createCard(input: $input) {
      id
      name
      nameEn
      nameRu
      cardType
      subType
      attackValue
      defenseValue
      boostValue
      bannerName
      count
      heroId
      imageUrl
      imageUrlRu
      createdAt
    }
  }
`;

export const UPDATE_CARD: TypedDocumentNode<UpdateCardMutation, UpdateVariables<UpdateCardInput>> = gql`
  mutation UpdateCard($id: String!, $input: UpdateCardInput!) {
    updateCard(id: $id, input: $input) {
      id
      name
      nameEn
      nameRu
      cardType
      subType
      attackValue
      defenseValue
      boostValue
      bannerName
      count
      heroId
      imageUrl
      imageUrlRu
      createdAt
    }
  }
`;

export const DELETE_CARD: TypedDocumentNode<DeleteCardMutation, IdVariables> = gql`
  mutation DeleteCard($id: String!) {
    deleteCard(id: $id)
  }
`;

export const cardsResource: ResourceHandler = {
  getList: async (client, params) => {
    const vars = buildListVariables(params, true);
    const data = await runQuery(client, GET_CARDS_LIST, { ...vars });
    return {
      items: data?.cardList.items ?? [],
      total: data?.cardList.total ?? 0,
    };
  },
  getOne: async (client, id) => {
    const data = await runQuery(client, GET_CARD, { id });
    return data?.adminCard;
  },
  create: async (client, input) => {
    const data = await runMutation(client, CREATE_CARD, { input: input as unknown as CreateCardInput });
    return data?.createCard;
  },
  update: async (client, id, input) => {
    const data = await runMutation(client, UPDATE_CARD, { id, input: input as UpdateCardInput });
    return data?.updateCard;
  },
  deleteOne: async (client, id) => {
    await runMutation(client, DELETE_CARD, { id });
  },
};
