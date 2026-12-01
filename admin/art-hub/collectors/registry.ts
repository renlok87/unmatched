import { isoTime, kindFromPath, listDirs, type WalkEntry } from '../fs-utils';
import { newestDate } from '../overview';
import { isAllowedRelPath } from '../path-guard';
import type { PipelineHealth, RecentFile, RunView, Vocabulary } from '../types';
import {
  CHARACTER_CATEGORIES,
  SOURCES,
  absOf,
  asArr,
  asNum,
  asObj,
  asStr,
  cleanPath,
  isObj,
  makeRef,
  newPage,
  readJson,
  refFromObj,
  strList,
  type Ctx,
  type J,
  type PageBuild,
  type PathObj,
  type RegEntry,
} from './context';

const FALLBACK_STATUS_VOCAB = [
  'не начато',
  'предложено',
  'измерено',
  'технически импортировано',
  'художественно принято',
];
const FALLBACK_STAGES = [
  'planned',
  'reference-images',
  'blockout',
  'tripo-source',
  'blender-candidate',
  'ue-editor-import',
  'ue-editor-frames',
  'live-packaged-probe',
];

export function buildVocab(ctx: Ctx, registry: J | undefined): Vocabulary {
  const vocab = asObj(registry?.vocabularies);
  const statusObj = asObj(vocab.status);
  const status = Object.keys(statusObj).length
    ? Object.entries(statusObj).map(([name, d]) => ({ name, description: asStr(d) ?? '' }))
    : FALLBACK_STATUS_VOCAB.map((name) => ({ name, description: '' }));
  const stage = strList(vocab.stage);
  const clipStatus: Record<string, string> = {
    proposed: 'предложено',
    draft_test: 'черновой тестовый файл',
    measured: 'измерено',
    technically_imported: 'технически импортировано',
    artistically_accepted: 'художественно принято',
    rejected: 'отклонено',
  };
  // Prefer labels from the clip-manifest schema description (project wording).
  const schema = readJson(ctx, SOURCES.clipSchema);
  const desc = asStr(schema?.description) ?? '';
  for (const m of desc.matchAll(/([a-z_]+) \(([^)]+)\)/g)) {
    const key = m[1]!;
    const text = m[2]!.split(',')[0]!.trim();
    const canonical = status.find((s) => text.startsWith(s.name));
    clipStatus[key] = canonical ? canonical.name : text;
  }
  const rej = /rejected\s+—\s+([^.]+)/.exec(desc);
  if (rej) clipStatus.rejected = rej[1]!.includes('отклон') ? 'отклонено' : rej[1]!.trim();
  return {
    status,
    statusRules: strList(vocab.statusRules),
    stage: stage.length ? stage : FALLBACK_STAGES,
    clipStatus,
  };
}

export function parseEntries(registry: J | undefined): RegEntry[] {
  return asArr(registry?.assets)
    .filter(isObj)
    .filter((a) => typeof a.id === 'string')
    .map((a) => ({
      raw: a,
      id: a.id as string,
      name: asStr(a.name) ?? (a.id as string),
      category: asStr(a.category) ?? 'unknown',
      parent: asStr(a.parent) ?? null,
      status: asStr(a.status) ?? null,
      stage: asStr(a.stage) ?? null,
      instances: asNum(a.instances) ?? 1,
    }));
}

export function entryPathObjs(e: RegEntry): PathObj[] {
  const out: PathObj[] = [];
  const add = (o: unknown, where: string) => {
    if (isObj(o) && typeof o.path === 'string') out.push({ obj: o, where, entryId: e.id });
  };
  const si = asObj(e.raw.sourceImages);
  add(si.selectionManifest, 'sourceImages.selectionManifest');
  asArr(si.recommended).forEach((o) => add(o, 'sourceImages.recommended'));
  asArr(si.excludedCandidates).forEach((o) => add(o, 'sourceImages.excluded'));
  asArr(e.raw.source3d).forEach((o) => add(o, 'source3d'));
  for (const l of asArr(e.raw.layers).filter(isObj)) {
    asArr(l.paths).forEach((o) => add(o, `layer:${asStr(l.layer) ?? '?'}`));
  }
  asArr(e.raw.evidence).forEach((o) => add(o, 'evidence'));
  asArr(e.raw.acceptanceEvidence).forEach((o) => add(o, 'acceptanceEvidence'));
  asArr(e.raw.plannedPaths).forEach((o) => add(o, 'plannedPaths'));
  return out;
}

export function topAncestor(e: RegEntry, byId: Map<string, RegEntry>): RegEntry {
  let cur = e;
  const seen = new Set<string>();
  while (cur.parent && byId.has(cur.parent) && !seen.has(cur.id)) {
    seen.add(cur.id);
    cur = byId.get(cur.parent)!;
  }
  return cur;
}

export interface RegistryPagesResult {
  entries: RegEntry[];
  byId: Map<string, RegEntry>;
  builds: Map<string, PageBuild>;
  characterIds: string[];
  propIds: string[];
  characterSet: Set<string>;
  pageOfEntry: Map<string, string>;
  allRegistryPaths: Set<string>;
  propPagesByGroupDir: Map<string, string[]>;
}

export function collectRegistryPages(repoRoot: string, registry: J | undefined, clips: J[]): RegistryPagesResult {
  const entries = parseEntries(registry);
  const byId = new Map(entries.map((e) => [e.id, e]));
  const builds = new Map<string, PageBuild>();
  const characterIds: string[] = [];
  const propIds: string[] = [];
  const pageOfEntry = new Map<string, string>();

  for (const e of entries) {
    const top = topAncestor(e, byId);
    if (CHARACTER_CATEGORIES.has(top.category) && top.parent === null) {
      if (!builds.has(top.id)) {
        builds.set(top.id, { page: newPage(top.id, 'character', top), entries: [], pathObjs: [], refPaths: [], files: [], runs: [] });
        characterIds.push(top.id);
      }
      builds.get(top.id)!.entries.push(e);
      pageOfEntry.set(e.id, top.id);
    }
  }
  for (const e of entries) {
    if (pageOfEntry.has(e.id)) continue;
    const top = topAncestor(e, byId);
    const b: PageBuild = { page: newPage(e.id, 'prop', e), entries: [e], pathObjs: [], refPaths: [], files: [], runs: [] };
    b.page.group = top.id === e.id ? (e.parent ?? e.id.split('.')[0]!) : top.id;
    builds.set(e.id, b);
    propIds.push(e.id);
    pageOfEntry.set(e.id, e.id);
  }

  // character keys (clip-manifest "character"), cue prefixes
  const charKeyOf = new Map<string, string>();
  const cuePrefixOf = new Map<string, string>();
  for (const c of clips) {
    const a = asStr(c.asset_id);
    const id = asStr(c.id);
    if (!a) continue;
    if (asStr(c.character) && !charKeyOf.has(a)) charKeyOf.set(a, c.character as string);
    if (id && !cuePrefixOf.has(a)) cuePrefixOf.set(a, id.split('-')[0]!);
  }
  // stub character pages for animation assets missing from the registry
  const animAssetIds = new Set<string>([...charKeyOf.keys(), ...listDirs(repoRoot, SOURCES.animationRefs)]);
  for (const id of animAssetIds) {
    if (!/^ASSET-/.test(id) || builds.has(id) || pageOfEntry.has(id)) continue;
    const b: PageBuild = { page: newPage(id, 'character'), entries: [], pathObjs: [], refPaths: [], files: [], runs: [] };
    b.page.name = charKeyOf.get(id) ?? id;
    b.page.shortName = b.page.name;
    b.page.discoveredNotes.push('Записи в asset-registry.json нет: страница собрана только по файлам на диске.');
    builds.set(id, b);
    characterIds.push(id);
  }
  for (const d of listDirs(repoRoot, SOURCES.animationRefs)) {
    if (cuePrefixOf.has(d)) continue;
    const cueDir = listDirs(repoRoot, `${SOURCES.animationRefs}/${d}`).find((c) => /^[A-Z]{2,5}-[A-Za-z]+/.test(c));
    if (cueDir) cuePrefixOf.set(d, cueDir.split('-')[0]!);
  }

  // registry paths per page
  const allRegistryPaths = new Set<string>();
  for (const b of builds.values()) {
    for (const e of b.entries) b.pathObjs.push(...entryPathObjs(e));
    b.refPaths = b.pathObjs
      .filter((p) => (asStr(p.obj.root) ?? 'repo') === 'repo' && asStr(p.obj.kind) !== 'ue-asset')
      .map((p) => cleanPath(p.obj.path as string));
    b.refPaths.forEach((p) => allRegistryPaths.add(p));
    const id = b.page.id;
    b.charKey = charKeyOf.get(id) ?? (b.page.kind === 'character' ? b.page.shortName.split(' ').pop() : undefined);
    if (b.page.kind === 'character') b.page.cuePrefix = cuePrefixOf.get(id);
  }

  const characterSet = new Set(characterIds);
  const propPagesByGroupDir = new Map<string, string[]>();
  for (const id of propIds) {
    const b = builds.get(id)!;
    const dirs = new Set<string>([id, b.page.group, id.split('.')[0]!]);
    for (const d of dirs) propPagesByGroupDir.set(d, [...(propPagesByGroupDir.get(d) ?? []), id]);
  }

  return {
    entries,
    byId,
    builds,
    characterIds,
    propIds,
    characterSet,
    pageOfEntry,
    allRegistryPaths,
    propPagesByGroupDir,
  };
}

export function buildHealth(
  ctx: Ctx,
  a: {
    registry: J | undefined;
    entries: RegEntry[];
    pageOfEntry: Map<string, string>;
    builds: Map<string, PageBuild>;
    unassignedRuns: RunView[];
    watched: WalkEntry[];
    pageOfFile: Map<string, string>;
    validationSummary: J | undefined;
    clips: J[];
    vocab: Vocabulary;
  },
): PipelineHealth {
  const byStatus = new Map<string, number>();
  const byStage = new Map<string, number>();
  for (const e of a.entries) {
    byStatus.set(e.status ?? '—', (byStatus.get(e.status ?? '—') ?? 0) + 1);
    byStage.set(e.stage ?? '—', (byStage.get(e.stage ?? '—') ?? 0) + 1);
  }
  const order = a.vocab.status.map((s) => s.name);
  const runs: PipelineHealth['runs'] = [];
  for (const [pageId, b] of a.builds) for (const r of b.runs) runs.push({ ...r, page: pageId });
  runs.push(...a.unassignedRuns);
  runs.sort((x, y) => (y.lastModified ?? '').localeCompare(x.lastModified ?? ''));

  const recentFiles: RecentFile[] = [...a.watched]
    .sort((x, y) => y.mtimeMs - x.mtimeMs)
    .slice(0, 40)
    .map((f) => ({
      path: f.rel,
      mtime: isoTime(f.mtimeMs)!,
      bytes: f.bytes,
      page: a.pageOfFile.get(f.rel),
      servable: isAllowedRelPath(f.rel),
      kind: kindFromPath(f.rel),
    }));

  const cases = asArr(a.validationSummary?.cases).filter(isObj);
  const clipCoverage = new Map<string, { assetId: string; character: string; required: number; filled: number; total: number }>();
  for (const c of a.clips) {
    if (asStr(c.role) !== 'production') continue;
    const id = asStr(c.asset_id) ?? '?';
    const row = clipCoverage.get(id) ?? { assetId: id, character: asStr(c.character) ?? id, required: 0, filled: 0, total: 0 };
    row.total++;
    if (c.required_mvp === true) row.required++;
    if (asStr(c.status) !== 'proposed' || asStr(asObj(c.source).type) !== 'none') row.filled++;
    clipCoverage.set(id, row);
  }

  const reports = a.watched
    .filter((f) => /^docs\/art-pipeline\/[^/]+-report\.(md|json)$/.test(f.rel))
    .map((f) => makeRef(ctx, f.rel, { role: 'отчёт пайплайна' }));

  const missing: PipelineHealth['missingReferenced'] = [];
  for (const e of a.entries) {
    for (const po of entryPathObjs(e)) {
      if (asStr(po.obj.expect) !== 'exists') continue;
      const r = refFromObj(ctx, po.obj, `registry:${e.id}`);
      if (r && r.exists === false) missing.push({ entryId: e.id, path: r.path, role: r.role });
    }
  }

  return {
    registry: {
      file: makeRef(ctx, SOURCES.registry, { role: 'реестр ассетов' }),
      snapshotDate: asStr(a.registry?.snapshotDate),
      fileMtime: isoTime(ctx.cache.stat(absOf(ctx, SOURCES.registry)).mtimeMs),
      latestLayerDate: newestDate(
        a.entries.flatMap((e) =>
          asArr(e.raw.layers)
            .filter(isObj)
            .flatMap((l) => [asStr(l.layer), ...asArr(l.paths).map((p) => asStr(asObj(p).path))]),
        ),
      ),
      total: a.entries.length,
      byStatus: [...byStatus.entries()]
        .map(([status, count]) => ({ status, count }))
        .sort((x, y) => order.indexOf(x.status) - order.indexOf(y.status)),
      byStage: [...byStage.entries()].map(([stage, count]) => ({ stage, count })),
      entries: a.entries.map((e) => ({
        id: e.id,
        name: e.name,
        status: e.status,
        stage: e.stage,
        page: a.pageOfEntry.get(e.id) ?? e.id,
        nextStep: asStr(e.raw.nextStep),
        blocker: asStr(e.raw.blocker),
      })),
    },
    runs,
    recentFiles,
    validation: {
      file: a.validationSummary ? makeRef(ctx, SOURCES.validationSummary, { role: 'сводка validate_clip' }) : undefined,
      pass: cases.filter((c) => c.result === 'pass').length,
      fail: cases.filter((c) => c.result === 'fail').length,
      expectationMet: cases.filter((c) => c.expectation_met === true).length,
      total: cases.length,
    },
    clipCoverage: [...clipCoverage.values()],
    reports,
    missingReferenced: missing.slice(0, 80),
    sources: ctx.sourcesMeta,
  };
}
