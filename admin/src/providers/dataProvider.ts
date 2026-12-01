import type { BaseRecord, DataProvider } from '@refinedev/core';
import { createClient, fetchExchange, gql, type TypedDocumentNode } from 'urql';
import { clearAuthTokens, refreshAccessToken } from './authProvider';
import { GRAPHQL_URL, type GraphQLErrorItem } from './graphqlConfig';

const getToken = (): string | null => localStorage.getItem('accessToken');

interface GraphQLRawEnvelope {
  errors?: GraphQLErrorItem[];
}

function responseNeedsTokenRefresh(status: number, body: GraphQLRawEnvelope | null): boolean {
  const codes = (body?.errors ?? [])
    .map((e) => e?.extensions?.code)
    .filter((c): c is string => typeof c === 'string');
  if (status === 403 || codes.includes('FORBIDDEN')) return false;
  return status === 401 || codes.includes('UNAUTHENTICATED');
}

/**
 * Custom fetch transport for urql providing automatic single-flight JWT refresh on
 * HTTP 401 / UNAUTHENTICATED without retrying FORBIDDEN (403) errors (AUD-P1-12 / AUD-ARC-06).
 */
const authFetch: typeof fetch = async (input, init) => {
  const sendWithToken = (token: string | null) => {
    const headers = new Headers(init?.headers);
    if (token) headers.set('Authorization', `Bearer ${token}`);
    else headers.delete('Authorization');
    return fetch(input, { ...init, headers });
  };

  const first = await sendWithToken(getToken());
  let parsed: GraphQLRawEnvelope | null = null;
  if (first.status === 401 || (first.headers.get('content-type') ?? '').includes('application/json')) {
    try {
      parsed = (await first.clone().json()) as GraphQLRawEnvelope;
    } catch {
      parsed = null;
    }
  }

  if (!responseNeedsTokenRefresh(first.status, parsed)) {
    return first;
  }

  const newToken = await refreshAccessToken();
  if (!newToken) {
    clearAuthTokens();
    return first;
  }

  return sendWithToken(newToken);
};

export const client = createClient({
  url: GRAPHQL_URL,
  exchanges: [fetchExchange],
  fetch: authFetch,
  fetchOptions: () => {
    const token = getToken();
    return token ? { headers: { Authorization: `Bearer ${token}` } } : {};
  },
});

// Shared DTO interfaces for list/detail pages (AUD-P2-10)
export interface AdminHeroListItem extends BaseRecord {
  id: string;
  name: string;
  nameEn: string;
  nameRu: string;
  set: string;
  health: number;
  fighterType: string;
  imageUrl?: string | null;
  avatarUrl?: string | null;
  createdAt: string;
}

export interface AdminHeroDetail extends AdminHeroListItem {
  movement?: number | null;
  color?: string | null;
  ability?: string | null;
  deckCards?: string | null;
  properties?: string | null;
  hasTokens?: boolean | null;
  sidekicks?: string | null;
  additionalMinis?: string | null;
  characterCardUrl?: string | null;
  miniModelUrl?: string | null;
  updatedAt?: string;
}

export interface AdminCardListItem extends BaseRecord {
  id: string;
  name: string;
  nameEn: string;
  nameRu: string;
  cardType: string;
  subType?: string | null;
  attackValue?: number | null;
  defenseValue?: number | null;
  boostValue?: number | null;
  bannerName?: string | null;
  count: number;
  heroId?: string;
  imageUrl?: string | null;
  imageUrlRu?: string | null;
  createdAt: string;
}

export interface AdminBoardListItem extends BaseRecord {
  id: string;
  name: string;
  nameEn: string;
  nameRu: string;
  set: string;
  width: number;
  height: number;
  imageUrl?: string | null;
  imageUrlDark?: string | null;
  createdAt: string;
}

export interface AdminBoardDetail extends AdminBoardListItem {
  cells?: string | null;
  features?: string | null;
  updatedAt?: string;
}

export interface AdminUserListItem extends BaseRecord {
  id: string;
  username: string;
  email: string;
  avatar?: string | null;
  role: string;
  createdAt: string;
  emailVerified?: string | boolean | null;
  stats?: {
    gamesPlayed: number;
    gamesWon: number;
    currentElo: number;
  } | null;
}

export interface AdminGameListItem extends BaseRecord {
  id: string;
  code?: string | null;
  mode: string;
  status: string;
  createdAt: string;
  boardId: string;
  boardName?: string | null;
  gamePlayers: Array<{
    username?: string | null;
    avatar?: string | null;
  }>;
}

export interface MatchmakingQueueItem extends BaseRecord {
  id: string;
  userId: string;
  username: string;
  avatar?: string | null;
  mode: string;
  elo: number;
  joinedAt: string;
  position: number;
}

export interface AuditLogItem extends BaseRecord {
  id: string;
  userId: string | null;
  action: string;
  ipAddress: string | null;
  success: boolean;
  timestamp: string;
  metadata: string | Record<string, unknown> | null;
}

// GraphQL queries для каждого ресурса
const GET_HEROES_LIST = gql`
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

const GET_HERO = gql`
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

const GET_CARDS_LIST = gql`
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

const GET_CARD = gql`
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

const GET_BOARDS_LIST = gql`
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

const GET_BOARD = gql`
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

const GET_USERS_LIST = gql`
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

const GET_USER = gql`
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

const GET_GAME = gql`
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

const GET_GAMES_LIST = gql`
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

const GET_MATCHMAKING_QUEUE = gql`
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

const GET_AUDIT_LOGS = gql`
  query GetAuditLogs($page: Int!, $limit: Int!) {
    auditLogs(page: $page, limit: $limit) {
      items {
        id
        action
        userId
        ipAddress
        success
        timestamp
        metadata
      }
      total
    }
  }
`;

// Мутации
const CREATE_HERO = gql`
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

const UPDATE_HERO = gql`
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

const DELETE_HERO = gql`
  mutation DeleteHero($id: String!) {
    deleteHero(id: $id)
  }
`;

const CREATE_CARD = gql`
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

const UPDATE_CARD = gql`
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

const DELETE_CARD = gql`
  mutation DeleteCard($id: String!) {
    deleteCard(id: $id)
  }
`;

const CREATE_BOARD = gql`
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

const UPDATE_BOARD = gql`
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

const DELETE_BOARD = gql`
  mutation DeleteBoard($id: String!) {
    deleteBoard(id: $id)
  }
`;

const UPDATE_USER = gql`
  mutation UpdateUser($id: String!, $input: UpdateUserInput!) {
    updateUser(id: $id, input: $input) {
      id
      username
      email
      role
    }
  }
`;

interface PaginatedResult<T = BaseRecord> {
  items: T[];
  total: number;
}

type GqlDataRecord = Record<string, unknown>;

function extractPaginated(root: GqlDataRecord, field: string, itemsKey: 'items' | 'users' = 'items'): PaginatedResult {
  const bucket = root[field] as Record<string, unknown> | undefined;
  const items = Array.isArray(bucket?.[itemsKey]) ? (bucket[itemsKey] as BaseRecord[]) : [];
  const total = typeof bucket?.total === 'number' ? bucket.total : 0;
  return { items, total };
}

function resolveRecordId(id: string | number | undefined, meta?: Record<string, unknown>): string | number | undefined {
  if (id !== undefined && id !== '') return id;
  if (typeof meta?.id === 'string' || typeof meta?.id === 'number') return meta.id;
  if (typeof meta?.identifier === 'string' || typeof meta?.identifier === 'number') return meta.identifier;
  return undefined;
}

export const dataProvider: DataProvider = {
  getList: async ({ resource, pagination, filters, sorters }) => {
    let query: TypedDocumentNode<GqlDataRecord, Record<string, unknown>>;
    let extractItems: (data: GqlDataRecord) => PaginatedResult;
    let supportsSearch = false;

    switch (resource) {
      case 'heroes':
        query = GET_HEROES_LIST;
        extractItems = (data) => extractPaginated(data, 'heroList');
        supportsSearch = true;
        break;
      case 'cards':
        query = GET_CARDS_LIST;
        extractItems = (data) => extractPaginated(data, 'cardList');
        supportsSearch = true;
        break;
      case 'boards':
        query = GET_BOARDS_LIST;
        extractItems = (data) => extractPaginated(data, 'boardList');
        supportsSearch = true;
        break;
      case 'users':
        query = GET_USERS_LIST;
        extractItems = (data) => extractPaginated(data, 'userList', 'users');
        supportsSearch = true;
        break;
      case 'games':
        query = GET_GAMES_LIST;
        extractItems = (data) => extractPaginated(data, 'gameList');
        supportsSearch = true;
        break;
      case 'matchmakingQueue':
        query = GET_MATCHMAKING_QUEUE;
        extractItems = (data) => extractPaginated(data, 'matchmakingQueue');
        break;
      case 'auditLogs':
        query = GET_AUDIT_LOGS;
        extractItems = (data) => extractPaginated(data, 'auditLogs');
        break;
      default:
        throw new Error(`No getList query found for resource: ${resource}`);
    }

    const page = pagination?.currentPage || 1;
    const perPage = pagination?.pageSize || 20;

    const variables: Record<string, unknown> =
      resource === 'matchmakingQueue' ? {} : { page, limit: perPage };

    if (supportsSearch) {
      if (filters) {
        for (const filter of filters) {
          if (
            'field' in filter &&
            (filter.field === 'q' || filter.field === 'search' || filter.operator === 'contains') &&
            filter.value !== undefined &&
            filter.value !== null &&
            filter.value !== ''
          ) {
            variables.search = String(filter.value);
            break;
          }
        }
      }

      const sorter = sorters?.[0];
      if (sorter) {
        variables.sortBy = sorter.field;
        variables.sortOrder = sorter.order;
      }
    }

    const result = await client.query<GqlDataRecord>(query, variables, { requestPolicy: 'network-only' }).toPromise();

    if (result.error) {
      console.error('[dataProvider] GraphQL error:', result.error);
      throw result.error;
    }

    const { items, total } = extractItems(result.data ?? {});
    return { data: items as never[], total };
  },

  getOne: async ({ resource, id, meta }) => {
    let query: TypedDocumentNode<GqlDataRecord, Record<string, unknown>>;
    let dataKey: string;

    switch (resource) {
      case 'heroes':
        query = GET_HERO;
        dataKey = 'adminHero';
        break;
      case 'cards':
        query = GET_CARD;
        dataKey = 'adminCard';
        break;
      case 'boards':
        query = GET_BOARD;
        dataKey = 'adminBoard';
        break;
      case 'users':
        query = GET_USER;
        dataKey = 'adminUser';
        break;
      case 'games':
        query = GET_GAME;
        dataKey = 'adminGame';
        break;
      default:
        throw new Error(`No getOne query found for resource: ${resource}`);
    }

    const actualId = resolveRecordId(id, meta as Record<string, unknown> | undefined);
    if (!actualId) {
      throw new Error(`No ID provided for resource: ${resource}`);
    }

    const result = await client.query<GqlDataRecord>(query, { id: String(actualId) }, { requestPolicy: 'network-only' }).toPromise();
    if (result.error) {
      throw result.error;
    }

    return { data: result.data?.[dataKey] as never };
  },

  create: async ({ resource, variables }) => {
    let query: TypedDocumentNode<GqlDataRecord, Record<string, unknown>>;
    let dataKey: string;

    switch (resource) {
      case 'heroes':
        query = CREATE_HERO;
        dataKey = 'createHero';
        break;
      case 'cards':
        query = CREATE_CARD;
        dataKey = 'createCard';
        break;
      case 'boards':
        query = CREATE_BOARD;
        dataKey = 'createBoard';
        break;
      default:
        throw new Error(`No create mutation found for resource: ${resource}`);
    }

    const result = await client.mutation<GqlDataRecord>(query, { input: variables }).toPromise();
    if (result.error) {
      throw result.error;
    }

    return { data: result.data?.[dataKey] as never };
  },

  update: async ({ resource, id, variables, meta }) => {
    let query: TypedDocumentNode<GqlDataRecord, Record<string, unknown>>;
    let dataKey: string;

    switch (resource) {
      case 'heroes':
        query = UPDATE_HERO;
        dataKey = 'updateHero';
        break;
      case 'cards':
        query = UPDATE_CARD;
        dataKey = 'updateCard';
        break;
      case 'boards':
        query = UPDATE_BOARD;
        dataKey = 'updateBoard';
        break;
      case 'users':
        query = UPDATE_USER;
        dataKey = 'updateUser';
        break;
      default:
        throw new Error(`No update mutation found for resource: ${resource}`);
    }

    const actualId = resolveRecordId(id, meta as Record<string, unknown> | undefined);
    if (!actualId) {
      throw new Error(`No ID provided for update resource: ${resource}`);
    }

    const result = await client.mutation<GqlDataRecord>(query, { id: String(actualId), input: variables }).toPromise();
    if (result.error) {
      throw result.error;
    }

    return { data: result.data?.[dataKey] as never };
  },

  deleteOne: async ({ resource, id, meta }) => {
    let query: TypedDocumentNode<GqlDataRecord, Record<string, unknown>>;

    switch (resource) {
      case 'heroes':
        query = DELETE_HERO;
        break;
      case 'cards':
        query = DELETE_CARD;
        break;
      case 'boards':
        query = DELETE_BOARD;
        break;
      default:
        throw new Error(`No delete mutation found for resource: ${resource}`);
    }

    const actualId = resolveRecordId(id, meta as Record<string, unknown> | undefined);
    if (!actualId) {
      throw new Error(`No ID provided for delete resource: ${resource}`);
    }

    const result = await client.mutation<GqlDataRecord>(query, { id: String(actualId) }).toPromise();
    if (result.error) {
      throw result.error;
    }

    return { data: { id: actualId } as never };
  },

  getApiUrl: () => GRAPHQL_URL,
};

export { gql };
