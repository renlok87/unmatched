/**
 * Non-blocking asynchronous Art Hub cache with background worker refresh,
 * debounced filesystem watching, and request coalescing (AUD-P0-16 / AUD-ARC-06).
 *
 * Eliminates the 30-44s synchronous Vite event-loop freeze on every `/__art-hub/*`
 * request: cached responses return in <5ms, concurrent refreshes coalesce onto one
 * in-flight promise, and full scans execute off the Vite event loop in a child worker.
 */
import { spawn, type ChildProcess } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { ArtHubAggregator } from './aggregate';
import type { ArtHubData } from './types';

const SNAPSHOT_REL = 'docs/art-pipeline/art-hub-snapshot.json';
const WATCH_SUBDIRS = [
  'art',
  'docs/art-pipeline',
  'docs/game-design/audio',
  'unreal/Unmatched/Config/Heroes',
] as const;

export interface AsyncArtHubStoreOptions {
  repoRoot: string;
  /** Optional injected aggregator (primarily for unit tests). Disables worker & preload by default. */
  aggregator?: ArtHubAggregator;
  /** Optional custom async compute callback (primarily for unit tests). */
  compute?: () => Promise<ArtHubData> | ArtHubData;
  /** Watch repo art/docs folders and schedule debounced background refreshes. */
  watch?: boolean;
  /** Debounce window for watcher-triggered refreshes (ms). */
  debounceMs?: number;
  /** Run aggregation in an out-of-process vite-node worker to avoid blocking Vite's event loop. */
  useWorkerProcess?: boolean;
  /** Read-only preload of docs/art-pipeline/art-hub-snapshot.json for instant cold start. */
  preloadSnapshot?: boolean;
}

function tryLoadSnapshot(repoRoot: string): ArtHubData | undefined {
  const snapPath = path.join(repoRoot, ...SNAPSHOT_REL.split('/'));
  try {
    if (!fs.existsSync(snapPath)) return undefined;
    const parsed = JSON.parse(fs.readFileSync(snapPath, 'utf8')) as Partial<ArtHubData>;
    if (parsed && parsed.schema === 'unmatched.art-hub/1' && Array.isArray(parsed.characters)) {
      return parsed as ArtHubData;
    }
  } catch {
    // Corrupt or partial snapshot on disk — ignore and build fresh asynchronously.
  }
  return undefined;
}

function resolveWorkerArtifacts(): { viteNodeBin: string; cliEntry: string } | null {
  const here = path.dirname(fileURLToPath(import.meta.url));
  const adminDir = path.resolve(here, '..');
  const cliEntry = path.join(here, 'cli.ts');
  const viteNodeBin = path.join(adminDir, 'node_modules', 'vite-node', 'vite-node.mjs');
  if (fs.existsSync(cliEntry) && fs.existsSync(viteNodeBin)) {
    return { viteNodeBin, cliEntry };
  }
  return null;
}

export class AsyncArtHubStore {
  private readonly repoRoot: string;
  private readonly aggregator?: ArtHubAggregator;
  private readonly customCompute?: () => Promise<ArtHubData> | ArtHubData;
  private readonly debounceMs: number;
  private readonly useWorkerProcess: boolean;

  private cached?: ArtHubData;
  private dirty = true;
  private inflight?: Promise<ArtHubData>;
  private activeChild?: ChildProcess;
  private watchers: fs.FSWatcher[] = [];
  private debounceTimer?: NodeJS.Timeout;
  private closed = false;

  constructor(opts: AsyncArtHubStoreOptions) {
    this.repoRoot = path.resolve(opts.repoRoot);
    this.aggregator = opts.aggregator;
    this.customCompute = opts.compute;
    const isInjected = Boolean(opts.aggregator || opts.compute);
    this.debounceMs = opts.debounceMs ?? 1500;
    this.useWorkerProcess = opts.useWorkerProcess ?? !isInjected;

    if (opts.preloadSnapshot ?? !isInjected) {
      const preloaded = tryLoadSnapshot(this.repoRoot);
      if (preloaded) {
        this.cached = preloaded;
        this.dirty = true;
      }
    }

    if (opts.watch ?? !isInjected) {
      this.startWatchers();
    }
  }

  /** Returns cached data in <5ms when warm, coalescing background refreshes without blocking the event loop. */
  async getData(options: { forceRefresh?: boolean } = {}): Promise<ArtHubData> {
    const force = Boolean(options.forceRefresh);
    if (this.cached && !force) {
      if (this.dirty && !this.inflight && !this.closed) {
        void this.refresh().catch(() => {
          /* keep serving last good snapshot on transient background error */
        });
      }
      return { ...this.cached, checkedAt: new Date().toISOString() };
    }
    return this.refresh();
  }

  /** Marks cache dirty (e.g. after fs change) and schedules a debounced background refresh. */
  markDirty(): void {
    this.dirty = true;
    if (this.closed) return;
    if (this.debounceTimer) clearTimeout(this.debounceTimer);
    this.debounceTimer = setTimeout(() => {
      this.debounceTimer = undefined;
      if (!this.closed && this.dirty && !this.inflight) {
        void this.refresh().catch(() => {
          /* keep last cached snapshot */
        });
      }
    }, this.debounceMs);
    this.debounceTimer.unref?.();
  }

  /** Triggers or joins the single in-flight refresh promise. */
  refresh(): Promise<ArtHubData> {
    if (this.inflight) return this.inflight;
    const p = this.runCompute()
      .then((data) => {
        this.cached = data;
        this.dirty = false;
        return data;
      })
      .finally(() => {
        if (this.inflight === p) this.inflight = undefined;
      });
    this.inflight = p;
    return p;
  }

  /** Releases all filesystem watchers, timers, and any running worker child process. */
  close(): void {
    this.closed = true;
    if (this.debounceTimer) {
      clearTimeout(this.debounceTimer);
      this.debounceTimer = undefined;
    }
    for (const w of this.watchers) {
      try {
        w.close();
      } catch {
        /* ignore */
      }
    }
    this.watchers = [];
    if (this.activeChild && !this.activeChild.killed) {
      try {
        this.activeChild.kill();
      } catch {
        /* ignore */
      }
      this.activeChild = undefined;
    }
  }

  private async runCompute(): Promise<ArtHubData> {
    if (this.customCompute) {
      return await this.customCompute();
    }
    if (this.useWorkerProcess) {
      const worker = resolveWorkerArtifacts();
      if (worker) {
        return await this.runWorkerProcess(worker.viteNodeBin, worker.cliEntry);
      }
    }
    // Async yield so we never synchronously starve the current turn before running fallback compute.
    await new Promise<void>((resolve) => setImmediate(resolve));
    const agg = this.aggregator ?? new ArtHubAggregator(this.repoRoot);
    return agg.get();
  }

  private runWorkerProcess(viteNodeBin: string, cliEntry: string): Promise<ArtHubData> {
    return new Promise<ArtHubData>((resolve, reject) => {
      const child = spawn(
        process.execPath,
        [viteNodeBin, cliEntry, '--json-stdout', '--repo', this.repoRoot],
        {
          cwd: path.dirname(path.dirname(cliEntry)),
          windowsHide: true,
          stdio: ['ignore', 'pipe', 'pipe'],
        },
      );
      this.activeChild = child;
      const stdoutChunks: Buffer[] = [];
      const stderrChunks: Buffer[] = [];
      child.stdout.on('data', (chunk: Buffer) => stdoutChunks.push(chunk));
      child.stderr.on('data', (chunk: Buffer) => stderrChunks.push(chunk));
      child.on('error', (err) => {
        if (this.activeChild === child) this.activeChild = undefined;
        reject(err);
      });
      child.on('close', (code) => {
        if (this.activeChild === child) this.activeChild = undefined;
        if (code !== 0) {
          const msg = Buffer.concat(stderrChunks).toString('utf8').trim().slice(0, 400);
          reject(new Error(`art-hub worker exited with code ${code}${msg ? `: ${msg}` : ''}`));
          return;
        }
        try {
          const raw = Buffer.concat(stdoutChunks).toString('utf8');
          resolve(JSON.parse(raw) as ArtHubData);
        } catch (err) {
          reject(new Error(`art-hub worker produced invalid JSON: ${err instanceof Error ? err.message : String(err)}`));
        }
      });
    });
  }

  private startWatchers(): void {
    for (const rel of WATCH_SUBDIRS) {
      const dir = path.join(this.repoRoot, ...rel.split('/'));
      if (!fs.existsSync(dir)) continue;
      try {
        const watcher = fs.watch(dir, { recursive: true }, (_event, filename) => {
          if (filename && String(filename).replace(/\\/g, '/').endsWith('art-hub-snapshot.json')) return;
          this.markDirty();
        });
        watcher.unref?.();
        watcher.on('error', () => {
          /* non-fatal watcher error */
        });
        this.watchers.push(watcher);
      } catch {
        // Recursive fs.watch unsupported on some platforms — manual ?refresh=1 still works.
      }
    }
  }
}
