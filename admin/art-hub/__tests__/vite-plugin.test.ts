import http from 'node:http';
import type { AddressInfo } from 'node:net';
import { afterAll, beforeAll, describe, expect, it } from 'vitest';
import { ArtHubAggregator } from '../aggregate';
import { AsyncArtHubStore } from '../async-store';
import type { ArtHubData } from '../types';
import { createArtHubMiddleware } from '../vite-plugin';
import { makeFixtureRepo, type FixtureRepo } from './fixture-repo';

interface HttpResult {
  status: number;
  headers: http.IncomingHttpHeaders;
  body: Buffer;
}

function request(port: number, method: string, reqPath: string): Promise<HttpResult> {
  return new Promise((resolve, reject) => {
    const req = http.request({ hostname: '127.0.0.1', port, method, path: reqPath }, (res) => {
      const chunks: Buffer[] = [];
      res.on('data', (c: Buffer) => chunks.push(c));
      res.on('end', () => resolve({ status: res.statusCode ?? 0, headers: res.headers, body: Buffer.concat(chunks) }));
    });
    req.on('error', reject);
    req.end();
  });
}

describe('art-hub vite-plugin: security headers, HEAD, non-blocking cache & coalescing (AUD-P0-16)', () => {
  let repo: FixtureRepo;
  let server: http.Server;
  let port: number;
  let store: AsyncArtHubStore;
  let computeCalls = 0;

  beforeAll(async () => {
    repo = makeFixtureRepo();
    const agg = new ArtHubAggregator(repo.root);
    store = new AsyncArtHubStore({
      repoRoot: repo.root,
      watch: false,
      useWorkerProcess: false,
      preloadSnapshot: false,
      compute: async () => {
        computeCalls += 1;
        await new Promise((r) => setTimeout(r, 25));
        return agg.get();
      },
    });
    const mw = createArtHubMiddleware({ repoRoot: repo.root, store });
    server = http.createServer((req, res) => {
      mw(req, res, () => {
        res.statusCode = 404;
        res.end('not handled');
      });
    });
    await new Promise<void>((resolve) => server.listen(0, '127.0.0.1', resolve));
    port = (server.address() as AddressInfo).port;
  });

  afterAll(async () => {
    store.close();
    await new Promise<void>((resolve) => server.close(() => resolve()));
    repo.cleanup();
  });

  it('coalesces concurrent cold requests and serves subsequent cache hits without recomputing', async () => {
    const [r1, r2, r3] = await Promise.all([
      request(port, 'GET', '/data'),
      request(port, 'GET', '/data'),
      request(port, 'GET', '/heroes'),
    ]);
    expect(r1.status).toBe(200);
    expect(r2.status).toBe(200);
    expect(r3.status).toBe(200);
    expect(computeCalls).toBe(1);

    const t0 = Date.now();
    const cached = await request(port, 'GET', '/data');
    const elapsed = Date.now() - t0;
    expect(cached.status).toBe(200);
    expect(computeCalls).toBe(1);
    expect(elapsed).toBeLessThan(100);
    const parsed = JSON.parse(cached.body.toString('utf8')) as ArtHubData;
    expect(parsed.schema).toBe('unmatched.art-hub/1');
  });

  it('triggers a fresh compute only on ?refresh=1', async () => {
    const before = computeCalls;
    const res = await request(port, 'GET', '/data?refresh=1');
    expect(res.status).toBe(200);
    expect(computeCalls).toBe(before + 1);
  });

  it('returns empty body with Content-Length on HEAD for JSON endpoints', async () => {
    const res = await request(port, 'HEAD', '/data');
    expect(res.status).toBe(200);
    expect(res.body.length).toBe(0);
    expect(Number(res.headers['content-length'])).toBeGreaterThan(0);
    expect(res.headers['cross-origin-resource-policy']).toBe('same-origin');
    expect(res.headers['cache-control']).toBe('no-store');
  });

  it('sets Cross-Origin-Resource-Policy: same-origin and Cache-Control: no-store on /file and /texture', async () => {
    const fileRes = await request(port, 'GET', '/file?path=docs/art-pipeline/asset-registry.json');
    expect(fileRes.status).toBe(200);
    expect(fileRes.headers['cross-origin-resource-policy']).toBe('same-origin');
    expect(fileRes.headers['cache-control']).toBe('no-store');
    expect(fileRes.headers['x-content-type-options']).toBe('nosniff');

    const headFile = await request(port, 'HEAD', '/file?path=docs/art-pipeline/asset-registry.json');
    expect(headFile.status).toBe(200);
    expect(headFile.body.length).toBe(0);

    const missTex = await request(port, 'GET', '/texture?model=art/pipeline-candidates/ASSET-HERO-001/m.glb&name=missing.png');
    expect(missTex.status).toBe(200);
    expect(missTex.headers['x-art-hub-missing']).toBe('1');
    expect(missTex.headers['cross-origin-resource-policy']).toBe('same-origin');
    expect(missTex.headers['cache-control']).toBe('no-store');

    const methodRes = await request(port, 'POST', '/data');
    expect(methodRes.status).toBe(405);
    expect(methodRes.headers['cross-origin-resource-policy']).toBe('same-origin');
  });
});
