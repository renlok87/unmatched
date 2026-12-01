import type { AuthProvider } from '@refinedev/core';
import {
  GRAPHQL_URL,
  type GraphQLErrorItem,
  hasAdminPanelRole,
  isForbiddenError,
  isUnauthenticatedError,
} from './graphqlConfig';

export interface AdminIdentity {
  id: string;
  email: string;
  username: string;
  role: string;
  avatar?: string | null;
}

interface LoginResponse {
  login: {
    accessToken: string;
    refreshToken: string;
    user: AdminIdentity;
  };
}

interface RefreshTokenResponse {
  refreshTokens: {
    accessToken: string;
    refreshToken: string;
  };
}

interface MeResponse {
  me: AdminIdentity | null;
}

interface GraphQLJsonPayload<T> {
  data?: T;
  errors?: GraphQLErrorItem[];
}

export function clearAuthTokens(): void {
  localStorage.removeItem('accessToken');
  localStorage.removeItem('refreshToken');
}

let inflightRefresh: Promise<string | null> | null = null;

/** Coalesced single-flight token refresh shared by authProvider and urql transport. */
export async function refreshAccessToken(): Promise<string | null> {
  if (inflightRefresh) return inflightRefresh;

  const refreshTokenValue = localStorage.getItem('refreshToken');
  if (!refreshTokenValue) return null;

  inflightRefresh = (async () => {
    try {
      const response = await fetch(GRAPHQL_URL, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          query: `
            mutation RefreshToken($refreshToken: String!) {
              refreshTokens(refreshToken: $refreshToken) {
                accessToken
                refreshToken
              }
            }
          `,
          variables: { refreshToken: refreshTokenValue },
        }),
      });

      const result = (await response.json()) as GraphQLJsonPayload<RefreshTokenResponse>;
      if (result.errors?.length || !result.data?.refreshTokens) {
        throw new Error('Failed to refresh token');
      }

      localStorage.setItem('accessToken', result.data.refreshTokens.accessToken);
      localStorage.setItem('refreshToken', result.data.refreshTokens.refreshToken);

      return result.data.refreshTokens.accessToken;
    } catch {
      clearAuthTokens();
      return null;
    } finally {
      inflightRefresh = null;
    }
  })();

  return inflightRefresh;
}

const fetchMe = async (token: string): Promise<AdminIdentity | null> => {
  try {
    const response = await fetch(GRAPHQL_URL, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({
        query: `
          query Me {
            me { id email username role avatar }
          }
        `,
      }),
    });

    const result = (await response.json()) as GraphQLJsonPayload<MeResponse>;
    return result.data?.me ?? null;
  } catch {
    return null;
  }
};

const getIdentity = async (): Promise<AdminIdentity | null> => {
  const token = localStorage.getItem('accessToken');
  if (!token) return null;

  const me = await fetchMe(token);
  if (me && hasAdminPanelRole(me.role)) return me;

  const newToken = await refreshAccessToken();
  if (newToken) {
    const refreshedMe = await fetchMe(newToken);
    if (refreshedMe && hasAdminPanelRole(refreshedMe.role)) return refreshedMe;
  }
  return null;
};

const getPermissions: AuthProvider['getPermissions'] = async () => {
  const identity = await getIdentity();
  return identity?.role ?? null;
};

export const authProvider: AuthProvider = {
  login: async ({ email, password }) => {
    try {
      const response = await fetch(GRAPHQL_URL, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          query: `
            mutation Login($email: String!, $password: String!) {
              login(input: { email: $email, password: $password }) {
                accessToken
                refreshToken
                user { id email username role }
              }
            }
          `,
          variables: { email, password },
        }),
      });

      const result = (await response.json()) as GraphQLJsonPayload<LoginResponse>;

      if (result.errors?.length || !result.data?.login) {
        return {
          success: false,
          error: {
            name: 'LoginError',
            message: result.errors?.[0]?.message || 'Invalid email or password',
          },
        };
      }

      if (!hasAdminPanelRole(result.data.login.user.role)) {
        clearAuthTokens();
        return {
          success: false,
          error: {
            name: 'ForbiddenError',
            message: 'Access denied: ADMIN or MODERATOR role is required for the admin panel.',
          },
        };
      }

      localStorage.setItem('accessToken', result.data.login.accessToken);
      localStorage.setItem('refreshToken', result.data.login.refreshToken);

      return {
        success: true,
        redirectTo: '/',
      };
    } catch {
      return {
        success: false,
        error: {
          name: 'NetworkError',
          message: 'Connection failed. Is the backend running?',
        },
      };
    }
  },

  logout: async () => {
    const token = localStorage.getItem('accessToken');
    if (token) {
      try {
        await fetch(GRAPHQL_URL, {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            Authorization: `Bearer ${token}`,
          },
          body: JSON.stringify({
            query: `
              mutation Logout {
                logout
              }
            `,
          }),
        });
      } catch (error) {
        console.error('Logout API call failed:', error);
      }
    }
    clearAuthTokens();
    return { success: true, redirectTo: '/login' };
  },

  check: async () => {
    const token = localStorage.getItem('accessToken');
    if (!token) {
      return { authenticated: false, redirectTo: '/login' };
    }

    const me = await fetchMe(token);
    if (me) {
      if (!hasAdminPanelRole(me.role)) {
        clearAuthTokens();
        return {
          authenticated: false,
          redirectTo: '/login',
          error: {
            name: 'ForbiddenError',
            message: 'Access denied: ADMIN or MODERATOR role required.',
          },
        };
      }
      return { authenticated: true };
    }

    const newToken = await refreshAccessToken();
    if (newToken) {
      const refreshedMe = await fetchMe(newToken);
      if (refreshedMe && hasAdminPanelRole(refreshedMe.role)) {
        return { authenticated: true };
      }
    }

    clearAuthTokens();
    return { authenticated: false, redirectTo: '/login' };
  },

  getIdentity,
  getPermissions,

  onError: async (error) => {
    if (isForbiddenError(error)) {
      return { error };
    }

    if (isUnauthenticatedError(error)) {
      const newToken = await refreshAccessToken();
      if (newToken) {
        return {};
      }
      return { logout: true, redirectTo: '/login' };
    }

    return { error };
  },
};
