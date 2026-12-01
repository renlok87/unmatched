import path from 'node:path';
import { FileCache, kindFromPath, mdTitle, stripMd, type WalkEntry } from '../fs-utils';
import type { DocView, FileRef, LatestLayerView, LayerView } from '../types';

export const OVERVIEW_SOURCES = {
  planStatus: 'docs/art-pipeline/plan-status.json',
  conceptRoot: 'art/imagegen/hero-quality-v1',
  heroLinks: 'docs/art-pipeline/hero-links.json',
  materialLibrary: 'docs/art-pipeline/material-library',
  materialPresets: 'docs/art-pipeline/material-library/um-material-presets-v1.json',
  materialSources: 'docs/art-pipeline/material-library/sources.json',
  materialTiles: 'art/material-library/v1/tiles',
  materialTilesSheet: 'art/material-library/v1/preview/tiles-sheet.png',
  decisions: 'docs/game-design/decisions',
  ueContent: 'unreal/Unmatched/Content',
  uePipelineCandidates: 'unreal/Unmatched/Content/PipelineCandidates',
  gameFighters: 'unreal/Unmatched/Config/Heroes/S08HeroesV2.json',
} as const;

/** Standard hero layers in UE, in pipeline order. */
export const STANDARD_UE_LAYERS = ['H2', 'H2LD', 'H3LD', 'Rig', 'H2Anim'] as const;

export type J = Record<string, unknown>;
export const isObj = (v: unknown): v is J => typeof v === 'object' && v !== null && !Array.isArray(v);
export const asObj = (v: unknown): J => (isObj(v) ? v : {});
export const asArr = (v: unknown): unknown[] => (Array.isArray(v) ? v : []);
export const asStr = (v: unknown): string | undefined =>
  typeof v === 'string' ? v : typeof v === 'number' || typeof v === 'boolean' ? String(v) : undefined;
export const asNum = (v: unknown): number | undefined => (typeof v === 'number' && Number.isFinite(v) ? v : undefined);
export const strList = (v: unknown): string[] => asArr(v).map(asStr).filter((s): s is string => s !== undefined);
export const cut = (s: string | undefined, max: number): string | undefined =>
  s === undefined ? undefined : s.length > max ? `${s.slice(0, max - 1)}…` : s;

export interface OverviewHelpers {
  root: string;
  cache: FileCache;
  watched: WalkEntry[];
  warnings: string[];
  vocabNames: string[];
  makeRef: (p: string, o?: { role?: string; origin?: string }) => FileRef;
  readJson: (rel: string) => J | undefined;
}

export function abs(h: OverviewHelpers, rel: string): string {
  return path.join(h.root, ...rel.split('/'));
}

/** Absolute or drive paths (C:/tmp/…) are outside the repo: shown as text only. */
export function isOutsideRepo(p: string): boolean {
  return /^[A-Za-z]:[\\/]/.test(p) || p.startsWith('/') || p.startsWith('\\\\') || p.split(/[\\/]/).includes('..');
}

/** FileRef for a repo path, or a text-only ref for a path outside the repo. */
export function refOrText(h: OverviewHelpers, p: string, role?: string): FileRef {
  if (isOutsideRepo(p)) {
    return {
      path: p.replace(/\\/g, '/'),
      root: 'repo',
      kind: kindFromPath(p),
      exists: null,
      servable: false,
      role: role ?? 'вне репозитория',
    };
  }
  return h.makeRef(p, { role });
}

const DATE_RE = /(?<!\d)(20\d{2})-?(0[1-9]|1[0-2])-?([0-2]\d|3[01])(?!\d)/g;

/** Newest YYYY-MM-DD found in the given strings (run ids 20260929-…, ISO dates). */
export function newestDate(texts: (string | undefined)[]): string | undefined {
  let best: string | undefined;
  for (const t of texts) {
    if (!t) continue;
    for (const m of t.matchAll(DATE_RE)) {
      const d = `${m[1]}-${m[2]}-${m[3]}`;
      if (!best || d > best) best = d;
    }
  }
  return best;
}

/**
 * Freshest layer of an entry: the newest date in the layer name or its paths,
 * ties (and layers without a date) resolved by the later position in layers[].
 */
export function latestLayerOf(layers: LayerView[], entryId: string, entryStatus: string | null): LatestLayerView | undefined {
  let best: { l: LayerView; date?: string; index: number } | undefined;
  layers
    .filter((l) => l.entryId === entryId)
    .forEach((l, index) => {
      const date = newestDate([l.layer, ...l.files.map((f) => f.path)]);
      const better = !best || (date ?? '') > (best.date ?? '') || ((date ?? '') === (best.date ?? '') && index > best.index);
      if (better) best = { l, date, index };
    });
  if (!best) return undefined;
  const b = best as { l: LayerView; date?: string; index: number };
  return { entryId, layer: b.l.layer, status: b.l.status, stage: b.l.stage, date: b.date, index: b.index, entryStatus };
}

export function docView(h: OverviewHelpers, rel: string, role?: string): DocView {
  const file = h.makeRef(rel, { role });
  const text = file.exists ? h.cache.readText(abs(h, rel), 64 * 1024) : undefined;
  const headings: string[] = [];
  let statusLine: string | undefined;
  let date = newestDate([path.posix.basename(rel)]);
  if (text) {
    let inFence = false;
    for (const raw of text.split(/\r?\n/)) {
      const line = raw.trim();
      if (line.startsWith('```')) inFence = !inFence;
      if (inFence) continue;
      const hm = /^##\s+(.+)$/.exec(line);
      if (hm && headings.length < 40) headings.push(cut(stripMd(hm[1]!), 140)!);
      if (!statusLine && /^(\*\*)?Дата:?(\*\*)?\s*/.test(line)) {
        statusLine = cut(stripMd(line), 400);
        date ??= newestDate([line]);
      }
    }
  }
  return { file, title: text ? mdTitle(text) : undefined, date, statusLine, headings };
}

/** ASSET-KING-ARTHUR-001 → king-arthur */
export function heroSlug(assetId: string): string {
  return assetId.replace(/^ASSET-/, '').replace(/-\d+$/, '').toLowerCase();
}
