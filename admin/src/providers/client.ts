import { createClient, fetchExchange, gql } from 'urql';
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

export { gql };
