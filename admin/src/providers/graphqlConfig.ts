/**
 * Shared GraphQL endpoint configuration and typed error classification for admin/ (AUD-P1-12 / AUD-ARC-06).
 *
 * In Vite dev mode, defaults to `/graphql` so `admin/vite.config.ts` proxies to the backend without CORS issues.
 * Override with `VITE_API_URL` (full GraphQL URL) or `VITE_BACKEND_URL` (origin).
 */

export interface GraphQLErrorItem {
  message?: string;
  extensions?: {
    code?: string;
    ruleCode?: string;
    [key: string]: unknown;
  };
}

export interface GraphQLLikeError {
  message?: string;
  graphQLErrors?: GraphQLErrorItem[];
  response?: { status?: number };
  status?: number;
}

export function resolveGraphqlUrl(): string {
  const apiUrl = import.meta.env.VITE_API_URL?.trim();
  if (apiUrl) return apiUrl;
  const backendUrl = import.meta.env.VITE_BACKEND_URL?.trim();
  if (backendUrl) return `${backendUrl.replace(/\/+$/, '')}/graphql`;
  if (import.meta.env.DEV) return '/graphql';
  return 'http://localhost:3000/graphql';
}

export const GRAPHQL_URL = resolveGraphqlUrl();

export const ALLOWED_ADMIN_ROLES = new Set(['ADMIN', 'MODERATOR']);

export function hasAdminPanelRole(role: string | null | undefined): boolean {
  return Boolean(role && ALLOWED_ADMIN_ROLES.has(role.toUpperCase()));
}

export function getErrorCodes(error: unknown): string[] {
  if (!error || typeof error !== 'object') return [];
  const gqlErrs = (error as GraphQLLikeError).graphQLErrors;
  if (!Array.isArray(gqlErrs)) return [];
  return gqlErrs
    .map((e) => e?.extensions?.code)
    .filter((code): code is string => typeof code === 'string' && code.length > 0);
}

export function isForbiddenError(error: unknown): boolean {
  if (!error || typeof error !== 'object') return false;
  const e = error as GraphQLLikeError;
  if (e.response?.status === 403 || e.status === 403) return true;
  return getErrorCodes(error).includes('FORBIDDEN');
}

export function isUnauthenticatedError(error: unknown): boolean {
  if (!error || typeof error !== 'object') return false;
  if (isForbiddenError(error)) return false;
  const e = error as GraphQLLikeError;
  if (e.response?.status === 401 || e.status === 401) return true;
  return getErrorCodes(error).includes('UNAUTHENTICATED');
}

export function formatErrorMessage(error: unknown, fallback = 'Request failed'): string {
  if (error instanceof Error && error.message) return error.message;
  if (error && typeof error === 'object' && 'message' in error && typeof (error as { message: unknown }).message === 'string') {
    return (error as { message: string }).message;
  }
  return fallback;
}
