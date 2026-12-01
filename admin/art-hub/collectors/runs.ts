import path from 'node:path';
import { isoTime, kindFromPath, listDirs, mdTitle, type WalkEntry } from '../fs-utils';
import type { FileRef, RunView } from '../types';
import {
  RUN_MARKER_DIRS,
  RUN_MARKER_FILES,
  RUN_META_DIRS,
  SOURCES,
  absOf,
  asArr,
  asObj,
  asStr,
  flatStrings,
  isObj,
  makeRef,
  readJson,
  short,
  type Ctx,
  type J,
  type PageBuild,
} from './context';

export function parseRun(ctx: Ctx, assetDir: string, runId: string, files: WalkEntry[], registryPaths: Set<string>): RunView {
  const dir = `${SOURCES.pipelineCandidates}/${assetDir}/${runId}`;
  const runFiles = files.filter((f) => f.rel.startsWith(`${dir}/`));
  const manifestCandidates = ['manifest.json', 'pipeline/manifest.json', 'run.json', 'reports/tripo-run.json'];
  let manifestRel: string | undefined;
  let manifest: J | undefined;
  for (const c of manifestCandidates) {
    const rel = `${dir}/${c}`;
    if (ctx.cache.stat(absOf(ctx, rel)).isFile) {
      manifest = readJson(ctx, rel);
      manifestRel = rel;
      if (manifest) break;
    }
  }
  const run: RunView = {
    id: runId,
    dir,
    assetDir,
    kind: 'run',
    stages: [],
    reports: [],
    previews: [],
    models: [],
    textures: [],
    otherFiles: 0,
    inRegistry: [...registryPaths].some((p) => p === dir || p.startsWith(`${dir}/`)),
  };
  if (manifest) {
    run.schema = asStr(manifest.schema);
    run.createdAt = asStr(manifest.created_at) ?? asStr(manifest.date) ?? asStr(manifest.created);
    run.toolVersion = asStr(asObj(manifest.tool).version) ?? asStr(manifest.tool_version);
    run.title = asStr(manifest.task) ?? asStr(manifest.title);
    const claims = asObj(manifest.claims);
    if (Object.keys(claims).length) run.claims = flatStrings(claims);
    const credits = manifest.credits_spent_by_this_run ?? manifest.credits_spent ?? manifest.credits;
    if (credits !== undefined) run.credits = short(credits, 120);
    const runPrefix = manifestRel!.slice(0, manifestRel!.lastIndexOf('/'));
    for (const [name, st] of Object.entries(asObj(manifest.stages))) {
      const s = asObj(st);
      const summary = asObj(s.summary);
      run.stages.push({
        name,
        status: asStr(s.status) ?? 'unknown',
        finishedAt: asStr(s.finished_at),
        backend: asStr(s.backend),
        passed: typeof summary.passed === 'boolean' ? summary.passed : undefined,
      });
      for (const [outPath, meta] of Object.entries(asObj(s.outputs))) {
        const sha = asStr(asObj(meta).sha256);
        if (sha) ctx.shaIndex.set(`${runPrefix}/${outPath}`, sha);
      }
    }
    for (const ex of asArr(manifest.exports).filter(isObj)) {
      const p = asStr(ex.path);
      const sha = asStr(ex.sha256);
      if (p && sha) ctx.shaIndex.set(`${runPrefix}/${p}`, sha);
    }
    if (run.schema?.includes('tripo-pipeline')) run.kind = 'tripo-pipeline';
    else if (run.schema?.includes('tripo-run')) run.kind = 'tripo-studio';
    else run.kind = 'manifest';
    run.manifest = makeRef(ctx, manifestRel!, { role: 'манифест прогона', origin: `run:${runId}` });
  }
  const readme = runFiles.find((f) => /\/README\.md$/i.test(f.rel) && f.rel.split('/').length === dir.split('/').length + 1);
  if (readme) {
    run.readme = makeRef(ctx, readme.rel, { role: 'README прогона', origin: `run:${runId}` });
    if (!run.title) run.title = mdTitle(ctx.cache.readText(absOf(ctx, readme.rel), 4096) ?? '');
  }
  let latest = 0;
  for (const f of runFiles) {
    latest = Math.max(latest, f.mtimeMs);
    const sub = f.rel.slice(dir.length + 1);
    const k = kindFromPath(f.rel);
    const origin = `run:${runId}`;
    const base = path.posix.basename(f.rel);
    if (k === 'glb' || k === 'gltf' || k === 'fbx' || k === 'bvh') {
      const folder = sub.split('/')[0];
      run.models.push(makeRef(ctx, f.rel, { role: `${folder === base ? '' : `${folder}/`}${base}`, origin }));
    } else if (k === 'image') {
      if (/(^|\/)textures\//.test(sub) || /^T_/.test(base)) run.textures.push(makeRef(ctx, f.rel, { origin }));
      else run.previews.push(makeRef(ctx, f.rel, { origin }));
    } else if (k === 'json' && /(^|\/)reports\//.test(sub)) {
      run.reports.push(makeRef(ctx, f.rel, { origin }));
    } else if (f.rel !== manifestRel && f.rel !== readme?.rel) {
      run.otherFiles++;
    }
  }
  if (latest) run.lastModified = isoTime(latest);
  // Re-resolve sha for refs created before the manifest indexed them.
  const fix = (r: FileRef) => (r.sha256 ? r : makeRef(ctx, r.path, { role: r.role, origin: r.origin }));
  run.models = run.models.map(fix);
  run.textures = run.textures.map(fix);
  return run;
}

export function collectRuns(
  ctx: Ctx,
  opts: {
    watched: WalkEntry[];
    builds: Map<string, PageBuild>;
    characterSet: Set<string>;
    propPagesByGroupDir: Map<string, string[]>;
    allRegistryPaths: Set<string>;
    pageOfFile: Map<string, string>;
  },
): RunView[] {
  const unassignedRuns: RunView[] = [];
  for (const assetDir of listDirs(ctx.root, SOURCES.pipelineCandidates)) {
    for (const runId of listDirs(ctx.root, `${SOURCES.pipelineCandidates}/${assetDir}`)) {
      if (RUN_META_DIRS.has(runId)) continue;
      const runRel = `${SOURCES.pipelineCandidates}/${assetDir}/${runId}`;
      const isRun =
        RUN_MARKER_FILES.some((m) => ctx.cache.stat(absOf(ctx, `${runRel}/${m}`)).isFile) ||
        RUN_MARKER_DIRS.some((m) => ctx.cache.stat(absOf(ctx, `${runRel}/${m}`)).isDir);
      if (!isRun) continue;
      const run = parseRun(ctx, assetDir, runId, opts.watched, opts.allRegistryPaths);
      let pageId: string | undefined;
      if (opts.characterSet.has(assetDir)) pageId = assetDir;
      else {
        const cands = opts.propPagesByGroupDir.get(assetDir) ?? [];
        const counts = cands
          .map((id) => ({ id, n: opts.builds.get(id)!.refPaths.filter((p) => p === run.dir || p.startsWith(`${run.dir}/`)).length }))
          .filter((x) => x.n > 0)
          .sort((a, b) => b.n - a.n);
        pageId = counts[0]?.id;
        if (!pageId) {
          const lower = runId.toLowerCase();
          pageId = cands.find((id) => {
            const suffix = id.includes('.') ? id.split('.').pop()!.toLowerCase() : '';
            return suffix.length >= 3 && (lower.includes(suffix) || lower.includes(suffix.replace(/s$/, '')));
          });
        }
        if (!pageId && opts.builds.has(assetDir)) pageId = assetDir;
      }
      if (pageId) {
        opts.builds.get(pageId)!.runs.push(run);
        for (const f of opts.watched) if (f.rel.startsWith(`${run.dir}/`)) opts.pageOfFile.set(f.rel, pageId);
      } else unassignedRuns.push(run);
    }
  }
  return unassignedRuns;
}
