import path from 'node:path';
import { FileCache, isoTime, kindFromPath, type WalkEntry } from '../fs-utils';
import { isAllowedRelPath } from '../path-guard';
import type {
  AssetPage,
  CreditsSection,
  FileKind,
  FileRef,
  ModelsSection,
  PipelineHealth,
  RunView,
} from '../types';

export const SOURCES = {
  registry: 'docs/art-pipeline/asset-registry.json',
  animationRefsManifests: 'docs/art-pipeline/animation-refs',
  clipManifest: 'docs/art-pipeline/animation-library/clip-manifest.json',
  clipSchema: 'docs/art-pipeline/animation-library/clip-manifest.schema.json',
  validationSummary: 'docs/art-pipeline/animation-library/validation/summary.json',
  videoToMotion: 'docs/art-pipeline/animation-library/VIDEO-TO-MOTION.md',
  rigContract: 'docs/art-pipeline/rig/rig-contract.json',
  rigContractDoc: 'docs/art-pipeline/rig/RIG-CONTRACT.md',
  ledgerDir: 'docs/art-pipeline/evidence',
  cueTable: 'docs/game-design/07-animation-vfx-audio.csv',
  pipelineCandidates: 'art/pipeline-candidates',
  animationRefs: 'art/animation-refs',
  artPipelineDocs: 'docs/art-pipeline',
  evidence: 'docs/game-design/evidence',
} as const;

/** The hub's own snapshot output; excluded from the watched set to avoid self-reference. */
export const SNAPSHOT_REL = 'docs/art-pipeline/art-hub-snapshot.json';
export const CHARACTER_CATEGORIES = new Set(['hero', 'sidekick']);
export const BLENDER_SUBDIRS = ['preview', 'export', 'textures', 'variants', 'tripo-source'];
export const RUN_META_DIRS = new Set(['source-specs', 'build-profiles', 'scripts', 'tools']);
/** A directory under art/pipeline-candidates/<ASSET>/ counts as a run only with one of these. */
export const RUN_MARKER_FILES = ['manifest.json', 'run.json', 'journal.jsonl', 'README.md', 'pipeline/manifest.json', 'reports/tripo-run.json'];
export const RUN_MARKER_DIRS = ['export', 'source', 'preview', 'reports', 'textures', 'fixtures', 'pipeline'];
export const STANDARD_CLIPS = ['Idle', 'LungeAttack', 'HitReact', 'DeathSettle'];
/** Extra roots searched for audio files (read-only, bounded). */
export const SOUND_SCAN_ROOTS = ['art', 'public', 'src', 'scraped-data', 'unreal/Unmatched/Content', 'docs/art-pipeline'];

/**
 * Cap of the shared `art/` walk. 20 000 was reached on 2026-10-21 (pipeline-candidates alone ~30 000 files after the
 * smart-mesh map kits and new figures): concept packages art/imagegen/concept-* were dropped silently.
 */
export const ART_WALK_MAX = 150_000;
export const SOUND_SCAN_MAX = 50_000;

export type J = Record<string, unknown>;
export const isObj = (v: unknown): v is J => typeof v === 'object' && v !== null && !Array.isArray(v);
export const asObj = (v: unknown): J => (isObj(v) ? v : {});
export const asArr = (v: unknown): unknown[] => (Array.isArray(v) ? v : []);
export const asStr = (v: unknown): string | undefined =>
  typeof v === 'string' ? v : typeof v === 'number' || typeof v === 'boolean' ? String(v) : undefined;
export const asNum = (v: unknown): number | undefined => {
  if (typeof v === 'number' && Number.isFinite(v)) return v;
  if (typeof v === 'string' && v.trim() !== '' && Number.isFinite(Number(v))) return Number(v);
  return undefined;
};
export const strList = (v: unknown): string[] => asArr(v).map(asStr).filter((s): s is string => s !== undefined);

export function short(v: unknown, max = 160): string | undefined {
  if (v === undefined || v === null) return undefined;
  const s = typeof v === 'string' ? v : JSON.stringify(v);
  return s.length > max ? `${s.slice(0, max - 1)}…` : s;
}

export function flatStrings(o: unknown, max = 600): Record<string, string> {
  const out: Record<string, string> = {};
  for (const [k, v] of Object.entries(asObj(o))) {
    const s = short(v, max);
    if (s !== undefined) out[k] = s;
  }
  return out;
}

export function cleanPath(p: string): string {
  return p.replace(/\\/g, '/').split('#')[0]!.replace(/\/+$/, '').replace(/^\.\//, '');
}

/** Nested manifest value as one readable line: `k: v; k2: a; b`. */
export function flatText(v: unknown, max = 1200): string | undefined {
  const walk = (x: unknown): string => {
    if (typeof x === 'string') return x;
    if (typeof x === 'number' || typeof x === 'boolean') return String(x);
    if (Array.isArray(x)) return x.map(walk).filter(Boolean).join('; ');
    if (isObj(x)) {
      return Object.entries(x)
        .map(([k, y]) => {
          const s = walk(y);
          return s ? `${k}: ${s}` : '';
        })
        .filter(Boolean)
        .join('; ');
    }
    return '';
  };
  const s = walk(v);
  if (!s) return undefined;
  return s.length > max ? `${s.slice(0, max - 1)}…` : s;
}

/**
 * Declared sha256 of every `{ path, sha256 }` object inside a video-refs manifest
 * (clips[], assets[].clips[].takes[], retakes[].takes[]: output, keyframes, input).
 * A path already indexed from another source keeps its value.
 */
export function indexManifestShas(ctx: Ctx, v: unknown, depth = 0): void {
  if (depth > 10) return;
  if (Array.isArray(v)) {
    for (const x of v) indexManifestShas(ctx, x, depth + 1);
    return;
  }
  if (!isObj(v)) return;
  const p = asStr(v.path);
  const sha = asStr(v.sha256);
  if (p && sha && /^[0-9a-f]{64}$/i.test(sha)) {
    const key = cleanPath(p);
    if (!ctx.shaIndex.has(key)) ctx.shaIndex.set(key, sha);
  }
  for (const x of Object.values(v)) if (typeof x === 'object' && x !== null) indexManifestShas(ctx, x, depth + 1);
}

/** Primitive fields of an object (all, or the listed keys); long strings are cut. */
export function pickPrims(o: J, keys?: string[]): Record<string, string | number> {
  const out: Record<string, string | number> = {};
  for (const k of keys ?? Object.keys(o)) {
    const v = o[k];
    if (typeof v === 'number' && Number.isFinite(v)) out[k] = v;
    else if (typeof v === 'string') out[k] = v.length > 240 ? `${v.slice(0, 239)}…` : v;
  }
  return out;
}

export function commonPrefixLen(a: string, b: string): number {
  let i = 0;
  while (i < a.length && i < b.length && a[i] === b[i]) i++;
  return i;
}

export function escapeRe(s: string): string {
  return s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}

export interface AggregateOptions {
  /** Verify declared sha256 for files up to this size (bytes). 0 disables. Default 16 MiB. */
  shaMaxBytes?: number;
  /** Extra roots for the sound scan (tests). */
  soundScanRoots?: string[];
  /** Cap of the shared `art/` walk (tests); default ART_WALK_MAX. */
  artWalkMax?: number;
}

export interface Ctx {
  root: string;
  cache: FileCache;
  warnings: string[];
  files: Map<string, WalkEntry>;
  shaIndex: Map<string, string>;
  shaMaxBytes: number;
  worktreeRoot?: string;
  sourcesMeta: PipelineHealth['sources'];
}

export interface RefOpts {
  role?: string;
  root?: string;
  kind?: string;
  sha256?: string;
  expect?: string;
  origin?: string;
}

export interface RegEntry {
  raw: J;
  id: string;
  name: string;
  category: string;
  parent: string | null;
  status: string | null;
  stage: string | null;
  instances: number;
}

export interface PathObj {
  obj: J;
  where: string;
  entryId: string;
}

export interface PageBuild {
  page: AssetPage;
  entries: RegEntry[];
  pathObjs: PathObj[];
  refPaths: string[];
  charKey?: string;
  files: WalkEntry[];
  runs: RunView[];
}

export function absOf(ctx: Ctx, rel: string): string {
  return path.join(ctx.root, ...rel.split('/'));
}

export function readJson(ctx: Ctx, rel: string, required = false): J | undefined {
  const res = ctx.cache.readJson(absOf(ctx, rel));
  if (res.error) {
    if (res.error !== 'missing') ctx.warnings.push(`Не удалось разобрать ${rel}: ${res.error} (файл, возможно, дописывается)`);
    else if (required) ctx.warnings.push(`Нет файла ${rel}`);
    return undefined;
  }
  if (!isObj(res.value)) {
    ctx.warnings.push(`${rel}: ожидался JSON-объект`);
    return undefined;
  }
  return res.value;
}

export function trackSource(ctx: Ctx, rel: string, error?: string) {
  const st = ctx.cache.stat(absOf(ctx, rel));
  ctx.sourcesMeta.push({ path: rel, exists: st.exists, mtime: isoTime(st.mtimeMs), ...(error ? { error } : {}) });
}

function ueAssetCandidates(p: string): string[] {
  const rest = p.replace(/^\/Game\//, '');
  const base = `unreal/Unmatched/Content/${rest}`;
  return [`${base}.uasset`, `${base}.umap`, base];
}

export function makeRef(ctx: Ctx, rawPath: string, o: RefOpts = {}): FileRef {
  const root: FileRef['root'] = o.root === 'art-worktree' ? 'art-worktree' : 'repo';
  const isUe = o.kind === 'ue-asset' || rawPath.startsWith('/Game/');
  const p = isUe ? rawPath : cleanPath(rawPath);
  let kind: FileKind = isUe ? 'ue-asset' : kindFromPath(p);
  let exists: boolean | null = null;
  let bytes: number | undefined;
  let mtimeMs: number | undefined;
  const baseRoot = root === 'repo' ? ctx.root : ctx.worktreeRoot;
  if (baseRoot) {
    const candidates = isUe ? ueAssetCandidates(p) : [p];
    exists = false;
    for (const c of candidates) {
      const st = ctx.cache.stat(path.join(baseRoot, ...c.split('/')));
      if (st.exists) {
        exists = true;
        if (st.isDir && !isUe) kind = 'dir';
        if (st.isFile) {
          bytes = st.bytes;
          mtimeMs = st.mtimeMs;
        }
        break;
      }
    }
  }
  const sha256 = o.sha256 ?? (isUe ? undefined : ctx.shaIndex.get(p));
  let shaCheck: FileRef['shaCheck'];
  if (!sha256) shaCheck = 'not-declared';
  else if (!exists || bytes === undefined || root !== 'repo') shaCheck = exists === false ? 'missing-file' : undefined;
  else if (ctx.shaMaxBytes <= 0 || bytes > ctx.shaMaxBytes) shaCheck = 'skipped-large';
  else {
    const actual = ctx.cache.sha256(absOf(ctx, p));
    shaCheck = actual === undefined ? undefined : actual === sha256.toLowerCase() ? 'match' : 'mismatch';
  }
  const servable = root === 'repo' && !isUe && kind !== 'dir' && exists === true && isAllowedRelPath(p);
  const ref: FileRef = { path: p, root, kind, exists, servable };
  if (o.role) ref.role = o.role;
  if (bytes !== undefined) ref.bytes = bytes;
  if (mtimeMs !== undefined) ref.mtime = isoTime(mtimeMs);
  if (sha256) ref.sha256 = sha256;
  if (shaCheck) ref.shaCheck = shaCheck;
  if (o.expect) ref.expect = o.expect;
  if (o.origin) ref.origin = o.origin;
  return ref;
}

export function refFromObj(ctx: Ctx, o: unknown, origin: string): FileRef | undefined {
  const obj = asObj(o);
  const p = asStr(obj.path);
  if (!p) return undefined;
  return makeRef(ctx, p, {
    role: asStr(obj.role),
    root: asStr(obj.root),
    kind: asStr(obj.kind),
    sha256: asStr(obj.sha256),
    expect: asStr(obj.expect),
    origin,
  });
}

export function dedupeRefs(refs: FileRef[]): FileRef[] {
  const map = new Map<string, FileRef>();
  for (const r of refs) {
    const key = `${r.root}:${r.path}`;
    const prev = map.get(key);
    if (!prev) map.set(key, r);
    else {
      map.set(key, {
        ...r,
        ...prev,
        role: prev.role ?? r.role,
        sha256: prev.sha256 ?? r.sha256,
        shaCheck: prev.shaCheck ?? r.shaCheck,
      });
    }
  }
  return [...map.values()];
}

export function emptyModels(): ModelsSection {
  return { sourceImages: [], models: [], previews: [], textures: [], runs: [], evidenceImages: [], evidenceImagesTotal: 0 };
}

export function emptyCredits(): CreditsSection {
  return { tripoUnit: 'Studio-кредиты', syntxUnit: 'токены SYNTX', tripoSpent: 0, syntxSpent: 0, entries: [] };
}

export function shortNameOf(name: string): string {
  return name.replace(/\s*\(.*$/, '').replace(/,.*$/, '').trim() || name;
}

export function newPage(id: string, kind: AssetPage['kind'], e?: RegEntry): AssetPage {
  const raw = e?.raw ?? {};
  return {
    id,
    kind,
    name: e?.name ?? id,
    shortName: shortNameOf(e?.name ?? id),
    category: e?.category ?? (kind === 'character' ? 'hero' : 'prop'),
    inRegistry: Boolean(e),
    instances: e?.instances ?? 1,
    status: e?.status ?? null,
    stage: e?.stage ?? null,
    backlog: strList(raw.backlog),
    parent: e?.parent ?? null,
    group: e?.parent ?? id.split('.')[0]!,
    nextStep: asStr(raw.nextStep),
    blocker: asStr(raw.blocker),
    doneCriteria: asStr(raw.doneCriteria),
    ownership: isObj(raw.ownership) ? flatStrings(raw.ownership) : undefined,
    manifest06: isObj(raw.manifest06) ? flatStrings(raw.manifest06, 2000) : undefined,
    members: [],
    layers: [],
    acts: [],
    reports: [],
    acceptanceEvidence: [],
    statusWarnings: [],
    discoveredNotes: [],
    models: emptyModels(),
    rig: null,
    clips: null,
    videoRefs: null,
    videoToMotion: null,
    sounds: null,
    credits: emptyCredits(),
    ueLayers: null,
  };
}
