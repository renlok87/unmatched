import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { authProvider } from './authProvider';
import { hasAdminPanelRole, isForbiddenError, isUnauthenticatedError } from './graphqlConfig';
import { textureUrl } from '../pages/art-hub/api';

function createMemoryStorage(): Storage {
  const store = new Map<string, string>();
  return {
    get length() {
      return store.size;
    },
    clear: () => store.clear(),
    getItem: (key: string) => store.get(key) ?? null,
    key: (idx: number) => Array.from(store.keys())[idx] ?? null,
    removeItem: (key: string) => {
      store.delete(key);
    },
    setItem: (key: string, value: string) => {
      store.set(key, String(value));
    },
  };
}

describe('admin authProvider & graphqlConfig (AUD-P1-12, AUD-P2-08)', () => {
  const origStorage = globalThis.localStorage;
  const origFetch = globalThis.fetch;

  beforeEach(() => {
    Object.defineProperty(globalThis, 'localStorage', {
      value: createMemoryStorage(),
      configurable: true,
      writable: true,
    });
  });

  afterEach(() => {
    Object.defineProperty(globalThis, 'localStorage', {
      value: origStorage,
      configurable: true,
      writable: true,
    });
    globalThis.fetch = origFetch;
    vi.restoreAllMocks();
  });

  it('allows only ADMIN and MODERATOR roles', () => {
    expect(hasAdminPanelRole('ADMIN')).toBe(true);
    expect(hasAdminPanelRole('MODERATOR')).toBe(true);
    expect(hasAdminPanelRole('USER')).toBe(false);
    expect(hasAdminPanelRole(undefined)).toBe(false);
  });

  it('rejects regular USER on login and stores no tokens', async () => {
    globalThis.fetch = vi.fn().mockResolvedValue({
      json: async () => ({
        data: {
          login: {
            accessToken: 'tok-user',
            refreshToken: 'ref-user',
            user: { id: 'u1', email: 'u@example.com', username: 'user', role: 'USER' },
          },
        },
      }),
    }) as unknown as typeof fetch;

    const res = await authProvider.login({ email: 'u@example.com', password: 'secret' });
    expect(res.success).toBe(false);
    expect(res.error?.name).toBe('ForbiddenError');
    expect(localStorage.getItem('accessToken')).toBeNull();
    expect(localStorage.getItem('refreshToken')).toBeNull();
  });

  it('accepts ADMIN on login and stores tokens', async () => {
    globalThis.fetch = vi.fn().mockResolvedValue({
      json: async () => ({
        data: {
          login: {
            accessToken: 'tok-admin',
            refreshToken: 'ref-admin',
            user: { id: 'a1', email: 'a@example.com', username: 'admin', role: 'ADMIN' },
          },
        },
      }),
    }) as unknown as typeof fetch;

    const res = await authProvider.login({ email: 'a@example.com', password: 'secret' });
    expect(res.success).toBe(true);
    expect(localStorage.getItem('accessToken')).toBe('tok-admin');
    expect(localStorage.getItem('refreshToken')).toBe('ref-admin');
  });

  it('does NOT call refreshTokens on FORBIDDEN in onError', async () => {
    localStorage.setItem('refreshToken', 'ref-1');
    const fetchSpy = vi.fn();
    globalThis.fetch = fetchSpy as unknown as typeof fetch;

    const err = { graphQLErrors: [{ extensions: { code: 'FORBIDDEN' } }] };
    expect(isForbiddenError(err)).toBe(true);
    expect(isUnauthenticatedError(err)).toBe(false);

    const out = await authProvider.onError(err);
    expect(fetchSpy).not.toHaveBeenCalled();
    expect(out.logout).toBeUndefined();
    expect(out.error).toBe(err);
  });

  it('calls refreshTokens once on UNAUTHENTICATED and logs out on failure', async () => {
    localStorage.setItem('refreshToken', 'ref-expired');
    globalThis.fetch = vi.fn().mockResolvedValue({
      json: async () => ({ errors: [{ message: 'Expired' }] }),
    }) as unknown as typeof fetch;

    const err = { graphQLErrors: [{ extensions: { code: 'UNAUTHENTICATED' } }] };
    expect(isUnauthenticatedError(err)).toBe(true);

    const out = await authProvider.onError(err);
    expect(globalThis.fetch).toHaveBeenCalledTimes(1);
    expect(out.logout).toBe(true);
  });

  it('handles unescaped % in textureUrl without throwing URIError (AUD-P2-08)', () => {
    expect(() => textureUrl('art/x/m.glb', 'foo%ZZbar.png')).not.toThrow();
    expect(textureUrl('art/x/m.glb', 'foo%ZZbar.png')).toContain('name=foo%25ZZbar.png');
  });
});
