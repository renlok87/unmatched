import { gql, type TypedDocumentNode } from 'urql';
import type {
  CreateHeroInput,
  CreateHeroMutation,
  CreateVariables,
  DeleteHeroMutation,
  GetHeroQuery,
  GetHeroesListQuery,
  IdVariables,
  ListQueryVariables,
  UpdateHeroInput,
  UpdateHeroMutation,
  UpdateVariables,
} from '../../types/graphql';
import { buildListVariables, runMutation, runQuery, type ResourceHandler } from './types';

export const GET_HEROES_LIST: TypedDocumentNode<GetHeroesListQuery, ListQueryVariables> = gql`
  query GetHeroesList($page: Int!, $limit: Int!, $search: String, $sortBy: String, $sortOrder: String) {
    heroList(page: $page, limit: $limit, search: $search, sortBy: $sortBy, sortOrder: $sortOrder) {
      items {
        id
        name
        nameEn
        nameRu
        set
        health
        fighterType
        imageUrl
        avatarUrl
        createdAt
      }
      total
    }
  }
`;

export const GET_HERO: TypedDocumentNode<GetHeroQuery, IdVariables> = gql`
  query GetHero($id: String!) {
    adminHero(id: $id) {
      id
      name
      nameEn
      nameRu
      set
      health
      fighterType
      movement
      color
      ability
      deckCards
      properties
      hasTokens
      sidekicks
      additionalMinis
      imageUrl
      avatarUrl
      characterCardUrl
      miniModelUrl
      cards {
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
        text
        textEn
        textRu
        imageUrl
        imageUrlRu
      }
      createdAt
      updatedAt
    }
  }
`;

export const CREATE_HERO: TypedDocumentNode<CreateHeroMutation, CreateVariables<CreateHeroInput>> = gql`
  mutation CreateHero($input: CreateHeroInput!) {
    createHero(input: $input) {
      id
      name
      nameEn
      nameRu
      set
      health
      fighterType
      movement
      color
      ability
      hasTokens
      sidekicks
      additionalMinis
      imageUrl
      avatarUrl
      characterCardUrl
      miniModelUrl
      createdAt
    }
  }
`;

export const UPDATE_HERO: TypedDocumentNode<UpdateHeroMutation, UpdateVariables<UpdateHeroInput>> = gql`
  mutation UpdateHero($id: String!, $input: UpdateHeroInput!) {
    updateHero(id: $id, input: $input) {
      id
      name
      nameEn
      nameRu
      set
      health
      fighterType
      movement
      color
      ability
      hasTokens
      sidekicks
      additionalMinis
      imageUrl
      avatarUrl
      characterCardUrl
      miniModelUrl
      createdAt
    }
  }
`;

export const DELETE_HERO: TypedDocumentNode<DeleteHeroMutation, IdVariables> = gql`
  mutation DeleteHero($id: String!) {
    deleteHero(id: $id)
  }
`;

export const heroesResource: ResourceHandler = {
  getList: async (client, params) => {
    const vars = buildListVariables(params, true);
    const data = await runQuery(client, GET_HEROES_LIST, { ...vars });
    return {
      items: data?.heroList.items ?? [],
      total: data?.heroList.total ?? 0,
    };
  },
  getOne: async (client, id) => {
    const data = await runQuery(client, GET_HERO, { id });
    return data?.adminHero;
  },
  create: async (client, input) => {
    const data = await runMutation(client, CREATE_HERO, { input: input as unknown as CreateHeroInput });
    return data?.createHero;
  },
  update: async (client, id, input) => {
    const data = await runMutation(client, UPDATE_HERO, { id, input: input as UpdateHeroInput });
    return data?.updateHero;
  },
  deleteOne: async (client, id) => {
    await runMutation(client, DELETE_HERO, { id });
  },
};
