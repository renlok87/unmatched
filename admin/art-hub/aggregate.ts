/**
 * Art-hub aggregator: builds a read-only view of the 3D/animation art
 * pipeline from files in the repo (no database, no network).
 *
 * Thin orchestrator over domain collectors under `./collectors/`,
 * overview builders under `./overview/`, audio (`./audio.ts`), and map kits (`./map-kits.ts`).
 */
import crypto from 'node:crypto';
import path from 'node:path';
import { AUDIO_SOURCES, audioRoots, buildAudio } from './audio';
import { attributeEvidenceAndReports, attributePageFiles, populatePages } from './collectors/characters';
import {
  ART_WALK_MAX,
  BLENDER_SUBDIRS,
  SNAPSHOT_REL,
  SOUND_SCAN_ROOTS,
  SOURCES,
  absOf,
  asArr,
  asObj,
  asStr,
  cleanPath,
  indexManifestShas,
  isObj,
  makeRef,
  readJson,
  trackSource,
  type AggregateOptions,
  type Ctx,
  type J,
} from './collectors/context';
import { buildCreditsOverview, parseLedger } from './collectors/credits';
import { collectMapKits, walkMapKits } from './collectors/map-kits';
import { findAudio } from './collectors/media';
import { buildHealth, buildVocab, collectRegistryPages } from './collectors/registry';
import { collectRuns } from './collectors/runs';
import { buildMentionIndex, ueTreeFingerprint } from './collectors/ue-layers';
import { FileCache, csvToObjects, listDirs, walkFiles, type WalkEntry } from './fs-utils';
import { OVERVIEW_SOURCES, buildDecisions, buildLookdev, buildMaterials, buildPlan, type OverviewHelpers } from './overview';
import type { ArtHubData, AudioOverview, LedgerEntry } from './types';

export { SNAPSHOT_REL, SOURCES, type AggregateOptions };

export class ArtHubAggregator {
  private cache = new FileCache();
  private last?: { fingerprint: string; data: ArtHubData };
  private artWalkTruncated = false;

  constructor(
    private readonly repoRoot: string,
    private readonly opts: AggregateOptions = {},
  ) {}

  /** Returns fresh data; reuses the previous result when no watched file changed (mtime/size). */
  get(): ArtHubData {
    this.cache.beginRun();
    const started = Date.now();
    const watched = this.walkWatched();
    const audioFiles = this.walkAudio();
    const mapKitFiles = walkMapKits(this.repoRoot);
    const sounds = this.scanSounds();
    const fp = crypto.createHash('sha1');
    for (const f of watched) fp.update(`${f.rel}\0${f.mtimeMs}\0${f.bytes}\n`);
    for (const f of audioFiles) fp.update(`A${f.rel}\0${f.mtimeMs}\0${f.bytes}\n`);
    // map kits are walked on their own: the shared `art/` walk is capped and could drop new images
    for (const f of mapKitFiles) fp.update(`M${f.rel}\0${f.mtimeMs}\0${f.bytes}\n`);
    for (const s of sounds) fp.update(`S${s}\n`);
    const cueSt = this.cache.stat(path.join(this.repoRoot, ...SOURCES.cueTable.split('/')));
    fp.update(`C${cueSt.mtimeMs ?? 0}:${cueSt.bytes ?? 0}`);
    const gameFightersSt = this.cache.stat(path.join(this.repoRoot, ...OVERVIEW_SOURCES.gameFighters.split('/')));
    fp.update(`F${gameFightersSt.mtimeMs ?? 0}:${gameFightersSt.bytes ?? 0}`);
    // UE layer folders are only stat-ed (not walked): two levels of directory mtimes
    fp.update(`U${ueTreeFingerprint(this.repoRoot)}`);
    const fingerprint = fp.digest('hex');
    if (this.last && this.last.fingerprint === fingerprint) {
      return { ...this.last.data, checkedAt: new Date().toISOString() } as ArtHubData;
    }
    const data = build(this.repoRoot, this.cache, watched, audioFiles, mapKitFiles, sounds, this.opts, fingerprint, started);
    if (this.artWalkTruncated) {
      data.warnings.push(
        `обход art/ остановлен на лимите файлов (${this.opts.artWalkMax ?? ART_WALK_MAX}): новые папки могут не попасть в хаб — поднять ART_WALK_MAX в aggregate.ts`,
      );
    }
    this.last = { fingerprint, data };
    return data;
  }

  private walkWatched(): WalkEntry[] {
    const root = this.repoRoot;
    const out: WalkEntry[] = [];
    const artMax = this.opts.artWalkMax ?? ART_WALK_MAX;
    const art = walkFiles(root, 'art', artMax);
    this.artWalkTruncated = art.length >= artMax;
    out.push(...art);
    out.push(...walkFiles(root, SOURCES.artPipelineDocs).filter((f) => f.rel !== SNAPSHOT_REL));
    for (const d of listDirs(root, SOURCES.evidence)) {
      if (/^(ART|GD)-/.test(d)) out.push(...walkFiles(root, `${SOURCES.evidence}/${d}`));
    }
    out.push(...walkFiles(root, OVERVIEW_SOURCES.decisions).filter((f) => /\.md$/i.test(f.rel)));
    for (const asset of listDirs(root, 'blender')) {
      for (const sub of BLENDER_SUBDIRS) out.push(...walkFiles(root, `blender/${asset}/${sub}`));
    }
    return out.filter((f) => !f.rel.endsWith('.pyc'));
  }

  /**
   * Audio docs and evidence (docs/game-design/audio, docs/game-design/evidence/AUDIO). Kept apart from
   * `watched` (recent files, mentions, evidence attribution stay art-only) but part of the fingerprint.
   */
  private walkAudio(): WalkEntry[] {
    return audioRoots().flatMap((r) => walkFiles(this.repoRoot, r));
  }

  /** Paths of audio files in the sound roots (names only; no stat of every file). */
  private scanSounds(): string[] {
    const roots = this.opts.soundScanRoots ?? SOUND_SCAN_ROOTS;
    const found: string[] = [];
    for (const r of roots) findAudio(this.repoRoot, r, found, 0);
    return found.sort();
  }
}

export function aggregate(repoRoot: string, opts: AggregateOptions = {}): ArtHubData {
  return new ArtHubAggregator(repoRoot, opts).get();
}

function build(
  repoRoot: string,
  cache: FileCache,
  watched: WalkEntry[],
  audioFiles: WalkEntry[],
  mapKitFiles: WalkEntry[],
  soundFiles: string[],
  opts: AggregateOptions,
  fingerprint: string,
  started: number,
): ArtHubData {
  const ctx: Ctx = {
    root: repoRoot,
    cache,
    warnings: [],
    files: new Map(watched.map((f) => [f.rel, f])),
    shaIndex: new Map(),
    shaMaxBytes: opts.shaMaxBytes ?? 16 * 1024 * 1024,
    sourcesMeta: [],
  };

  // ---- sources
  const registry = readJson(ctx, SOURCES.registry, true);
  trackSource(ctx, SOURCES.registry, registry ? undefined : 'нет или не разобран');
  const worktree = asStr(asObj(asObj(registry?.vocabularies).pathRoots)['art-worktree']);
  const wtPath = worktree ? /([A-Za-z]:[\\/][^\s]+)/.exec(worktree)?.[1] : undefined;
  if (wtPath) ctx.worktreeRoot = wtPath;

  const clipManifest = readJson(ctx, SOURCES.clipManifest);
  trackSource(ctx, SOURCES.clipManifest, clipManifest ? undefined : 'нет или не разобран');
  const rigContract = readJson(ctx, SOURCES.rigContract);
  trackSource(ctx, SOURCES.rigContract, rigContract ? undefined : 'нет или не разобран');
  const validationSummary = readJson(ctx, SOURCES.validationSummary);
  trackSource(ctx, SOURCES.validationSummary);
  const v2mText = ctx.cache.readText(absOf(ctx, SOURCES.videoToMotion));
  trackSource(ctx, SOURCES.videoToMotion, v2mText ? undefined : 'нет файла');
  const cueCsv = ctx.cache.readText(absOf(ctx, SOURCES.cueTable), 1024 * 1024);
  trackSource(ctx, SOURCES.cueTable, cueCsv ? undefined : 'нет файла');

  const ledgerRel = watched
    .filter((f) => f.rel.startsWith(`${SOURCES.ledgerDir}/`) && f.rel.endsWith('/credits-ledger.json'))
    .sort((a, b) => b.mtimeMs - a.mtimeMs)[0]?.rel;
  const ledger = ledgerRel ? readJson(ctx, ledgerRel) : undefined;
  if (ledgerRel) trackSource(ctx, ledgerRel, ledger ? undefined : 'не разобран');
  else ctx.warnings.push('Не найден журнал кредитов docs/art-pipeline/evidence/*/credits-ledger.json');

  const refManifests: { rel: string; data: J }[] = [];
  for (const f of watched) {
    const isDocManifest = f.rel.startsWith(`${SOURCES.animationRefsManifests}/`) && f.rel.endsWith('.json');
    const isAssetManifest = /^art\/animation-refs\/[^/]+\/manifest\.json$/.test(f.rel);
    if (isDocManifest || isAssetManifest) {
      const data = readJson(ctx, f.rel);
      if (data) refManifests.push({ rel: f.rel, data });
      trackSource(ctx, f.rel, data ? undefined : 'не разобран');
    }
  }
  for (const { data } of refManifests) indexManifestShas(ctx, data);
  const clips = asArr(clipManifest?.clips).filter(isObj);
  for (const c of clips) {
    for (const f of asArr(asObj(c.source).files).filter(isObj)) {
      if (asStr(f.path) && asStr(f.sha256)) ctx.shaIndex.set(cleanPath(f.path as string), f.sha256 as string);
    }
  }

  const vocab = buildVocab(ctx, registry);
  const vocabNames = vocab.status.map((s) => s.name);

  // ---- registry, attribution & runs
  const regPages = collectRegistryPages(repoRoot, registry, clips);
  const { entries, byId, builds, characterIds, propIds, characterSet, pageOfEntry, allRegistryPaths, propPagesByGroupDir } = regPages;

  const pageOfFile = attributePageFiles(watched, builds, characterSet, propPagesByGroupDir);
  const unassignedRuns = collectRuns(ctx, { watched, builds, characterSet, propPagesByGroupDir, allRegistryPaths, pageOfFile });
  const pagesInOrder = [...characterIds, ...propIds].map((id) => builds.get(id)!);
  attributeEvidenceAndReports(ctx, watched, pagesInOrder, pageOfFile);

  // ---- ledger, cue table, overview helpers & audio
  const ledgerEntries = parseLedger(ledger);
  const attributed = new Set<LedgerEntry>();
  const cueRows = cueCsv ? csvToObjects(cueCsv) : [];

  const overviewHelpers: OverviewHelpers = {
    root: repoRoot,
    cache,
    watched,
    warnings: ctx.warnings,
    vocabNames,
    makeRef: (p, o) => makeRef(ctx, p, o ?? {}),
    readJson: (rel) => readJson(ctx, rel),
  };
  const mentionIndex = buildMentionIndex(overviewHelpers);

  const audio: AudioOverview = buildAudio(overviewHelpers, {
    files: audioFiles,
    soundFiles,
    ledgerRel,
    ledgerEntries,
    syntxUnit: asStr(asObj(ledger?.syntx).unit),
  });
  for (const e of audio.spends.entries) attributed.add(e);
  trackSource(ctx, AUDIO_SOURCES.registry, audio.registry.file.exists ? audio.registry.error : 'нет файла');
  trackSource(ctx, AUDIO_SOURCES.voScript, audio.vo.script.exists ? undefined : 'нет файла');
  trackSource(ctx, AUDIO_SOURCES.productionLog, audio.vo.log.exists ? undefined : 'нет файла');

  // ---- per-page assembly
  populatePages(ctx, {
    builds,
    byId,
    vocab,
    vocabNames,
    rigContract,
    clips,
    clipManifest,
    validationSummary,
    refManifests,
    v2mText,
    soundFiles,
    cueRows,
    audio,
    ledgerEntries,
    attributed,
    overviewHelpers,
    mentionIndex,
  });

  const characters = characterIds.map((id) => builds.get(id)!.page);
  const props = propIds.map((id) => builds.get(id)!.page);

  // ---- overview sections
  const credits = buildCreditsOverview(ctx, ledger, ledgerRel, ledgerEntries, attributed);
  const health = buildHealth(ctx, {
    registry,
    entries,
    pageOfEntry,
    builds,
    unassignedRuns,
    watched,
    pageOfFile,
    validationSummary,
    clips,
    vocab,
  });

  const plan = buildPlan(overviewHelpers);
  trackSource(ctx, OVERVIEW_SOURCES.planStatus, plan.exists ? plan.error : 'нет файла (трек plan ещё не записал)');
  const materials = buildMaterials(overviewHelpers);
  trackSource(ctx, OVERVIEW_SOURCES.materialPresets, materials.presets ? undefined : 'нет или не разобран');
  trackSource(ctx, OVERVIEW_SOURCES.materialSources, materials.sources ? undefined : 'нет или не разобран');
  const lookdev = buildLookdev(
    overviewHelpers,
    characters.filter((c) => c.inRegistry).map((c) => ({ id: c.id, shortName: c.shortName })),
  );
  trackSource(ctx, OVERVIEW_SOURCES.gameFighters);
  const decisions = buildDecisions(overviewHelpers);
  const mapKits = collectMapKits(ctx, overviewHelpers, mapKitFiles);

  return {
    schema: 'unmatched.art-hub/1',
    generatedAt: new Date().toISOString(),
    checkedAt: new Date().toISOString(),
    durationMs: Date.now() - started,
    fingerprint,
    vocab,
    characters,
    props,
    credits,
    pipelineHealth: health,
    plan,
    lookdev,
    materials,
    audio,
    mapKits,
    decisions,
    warnings: ctx.warnings,
  };
}
