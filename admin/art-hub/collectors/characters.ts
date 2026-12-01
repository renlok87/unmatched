import path from 'node:path';
import { isoTime, kindFromPath, mdDecision, mdTitle, type WalkEntry } from '../fs-utils';
import { latestLayerOf, type MentionIndex, type OverviewHelpers } from '../overview';
import type { ActView, AudioOverview, FileRef, LayerView, LedgerEntry, MemberEntry, Vocabulary } from '../types';
import {
  SOURCES,
  absOf,
  asArr,
  asStr,
  commonPrefixLen,
  isObj,
  makeRef,
  refFromObj,
  short,
  type Ctx,
  type J,
  type PageBuild,
  type RegEntry,
} from './context';
import { buildPageCredits } from './credits';
import { buildModels, buildSounds, buildV2M, buildVideoRefs } from './media';
import { buildClips, buildRig } from './rig-clips';
import { collectCharacterUeLayers } from './ue-layers';

function attributeByReference(builds: Map<string, PageBuild>, rel: string, candidates: string[]): string | undefined {
  let best: { id: string; score: number } | undefined;
  const base = path.posix.basename(rel);
  for (const id of candidates) {
    for (const p of builds.get(id)!.refPaths) {
      let score = 0;
      if (p === rel) score = 1_000_000 + p.length;
      else if (rel.startsWith(`${p}/`)) score = 100_000 + p.length;
      else {
        const dir = path.posix.dirname(p);
        if (dir.split('/').length >= 3 && rel.startsWith(`${dir}/`)) {
          score = dir.length * 100 + commonPrefixLen(base, path.posix.basename(p));
        }
      }
      if (score > 0 && (!best || score > best.score)) best = { id, score };
    }
  }
  return best?.id;
}

export function attributePageFiles(
  watched: WalkEntry[],
  builds: Map<string, PageBuild>,
  characterSet: Set<string>,
  propPagesByGroupDir: Map<string, string[]>,
): Map<string, string> {
  const pageOfFile = new Map<string, string>();
  for (const f of watched) {
    const parts = f.rel.split('/');
    let pageId: string | undefined;
    if (parts[0] === 'blender' && parts[1]) {
      if (characterSet.has(parts[1])) pageId = parts[1];
      else if (propPagesByGroupDir.has(parts[1])) {
        const cands = propPagesByGroupDir.get(parts[1])!;
        pageId = attributeByReference(builds, f.rel, cands) ?? cands.find((c) => c === parts[1]) ?? (cands.length === 1 ? cands[0] : undefined);
      } else {
        pageId = attributeByReference(
          builds,
          f.rel,
          [...builds.keys()].filter((id) => builds.get(id)!.refPaths.includes(f.rel)),
        );
      }
    } else if (parts[0] === 'art' && parts[1] === 'animation-refs' && parts[2]) {
      if (builds.has(parts[2]) && characterSet.has(parts[2])) pageId = parts[2];
    }
    if (pageId) {
      pageOfFile.set(f.rel, pageId);
      builds.get(pageId)!.files.push(f);
    }
  }
  return pageOfFile;
}

export function attributeEvidenceAndReports(
  ctx: Ctx,
  watched: WalkEntry[],
  pagesInOrder: PageBuild[],
  pageOfFile: Map<string, string>,
): void {
  // An evidence folder belongs to a page only when its backlog id is unambiguous
  // (ART-004 → Medusa); shared ids (ART-003 blockouts/markers, ART-009 decor) are skipped
  // unless all candidates share one group whose root page carries the id (ART-005 → board).
  const evidenceOwner = new Map<string, PageBuild>();
  const backlogIds = new Set(pagesInOrder.flatMap((b) => b.page.backlog));
  for (const bl of backlogIds) {
    if (!/^ART-/.test(bl)) continue;
    const cands = pagesInOrder.filter((b) => b.page.backlog.includes(bl));
    if (cands.length === 1) evidenceOwner.set(bl, cands[0]!);
    else if (cands.length > 1 && cands.every((c) => c.page.group === cands[0]!.page.group)) {
      const rootPage = cands.find((c) => c.page.id === c.page.group);
      if (rootPage) evidenceOwner.set(bl, rootPage);
    }
  }
  const evidenceImages = new Map<PageBuild, WalkEntry[]>();
  for (const f of watched) {
    const m = /^docs\/game-design\/evidence\/([^/]+)\//.exec(f.rel);
    if (!m) continue;
    const owner = evidenceOwner.get(m[1]!);
    if (!owner) continue;
    if (!pageOfFile.has(f.rel)) pageOfFile.set(f.rel, owner.page.id);
    if (kindFromPath(f.rel) === 'image') evidenceImages.set(owner, [...(evidenceImages.get(owner) ?? []), f]);
  }
  for (const [owner, imgs] of evidenceImages) {
    const refPaths = new Set(owner.refPaths);
    const sorted = imgs.filter((f) => !refPaths.has(f.rel)).sort((x, y) => y.mtimeMs - x.mtimeMs);
    owner.page.models.evidenceImagesTotal = sorted.length;
    owner.page.models.evidenceImages = sorted.slice(0, 48).map((f) => makeRef(ctx, f.rel, { origin: 'evidence' }));
  }
  const reportFiles = watched.filter((f) => /^docs\/art-pipeline\/[^/]+\.(md|json)$/.test(f.rel) && /report/i.test(f.rel));
  for (const b of pagesInOrder) {
    const names = new Set<string>();
    const add = (s: string | undefined) => {
      if (s && s.length >= 4) names.add(s.toLowerCase().replace(/[\s_]+/g, '-'));
    };
    add(b.page.shortName);
    if (b.page.kind === 'character') add(b.charKey);
    add(asStr(b.entries[0]?.raw.contentKey));
    const suffix = b.page.id.includes('.') ? b.page.id.split('.').pop() : undefined;
    add(suffix);
    for (const f of reportFiles) {
      const base = path.posix.basename(f.rel).toLowerCase();
      const referenced = b.refPaths.includes(f.rel);
      if (referenced || [...names].some((n) => base.includes(n) || base.includes(n.replace(/s$/, '')))) {
        b.page.reports.push(makeRef(ctx, f.rel, { role: referenced ? 'в реестре' : 'по имени файла', origin: referenced ? 'registry' : 'scan' }));
        if (!pageOfFile.has(f.rel)) pageOfFile.set(f.rel, b.page.id);
      }
    }
  }
}

export function discoverNotes(b: PageBuild): void {
  const page = b.page;
  const unregisteredRuns = b.runs.filter((r) => !r.inRegistry);
  for (const r of unregisteredRuns) {
    page.discoveredNotes.push(
      `На диске есть прогон ${r.id} (${r.models.length} моделей, ${r.previews.length} превью${r.createdAt ? `, ${r.createdAt}` : ''}), которого нет в asset-registry.json — реестр ещё не обновлён${page.stage ? ` (стадия в реестре: ${page.stage})` : ''}.`,
    );
  }
  const vr = page.videoRefs;
  if (vr && vr.cues.some((c) => c.takes.some((t) => t.video)) && !page.layers.some((l) => /animation-refs|видео/i.test(l.layer))) {
    const n = vr.cues.reduce((s, c) => s + c.takes.filter((t) => t.video).length, 0);
    page.discoveredNotes.push(`Найдено видео-референсов: ${n}; слоя видео-референсов в реестре нет.`);
  }
  if (vr && !vr.manifest && vr.cues.some((c) => c.takes.some((t) => t.video))) {
    page.discoveredNotes.push('Для роликов этого персонажа нет манифеста видео-референсов — пригодность не оценена.');
  } else if (vr?.manifest) {
    const unrecorded = vr.cues.flatMap((c) => c.takes.filter((t) => t.video && !t.manifestRecord).map((t) => `${c.cue} ${t.take}`));
    if (unrecorded.length) {
      page.discoveredNotes.push(
        `Ролики без записи в ${vr.manifest.path} (пригодность не оценена): ${unrecorded.join(', ')} — манифест ещё не обновлён.`,
      );
    }
  }
}

export function populatePages(
  ctx: Ctx,
  opts: {
    builds: Map<string, PageBuild>;
    byId: Map<string, RegEntry>;
    vocab: Vocabulary;
    vocabNames: string[];
    rigContract: J | undefined;
    clips: J[];
    clipManifest: J | undefined;
    validationSummary: J | undefined;
    refManifests: { rel: string; data: J }[];
    v2mText: string | undefined;
    soundFiles: string[];
    cueRows: Record<string, string>[];
    audio: AudioOverview;
    ledgerEntries: LedgerEntry[];
    attributed: Set<LedgerEntry>;
    overviewHelpers: OverviewHelpers;
    mentionIndex: MentionIndex;
  },
): void {
  const rank = (s: string | null | undefined) => (s ? opts.vocabNames.indexOf(s) : -1);
  const accepted = opts.vocabNames[opts.vocabNames.length - 1];

  for (const b of opts.builds.values()) {
    const page = b.page;
    page.members = b.entries
      .filter((e) => e.id !== page.id)
      .map<MemberEntry>((e) => ({
        id: e.id,
        name: e.name,
        category: e.category,
        status: e.status,
        stage: e.stage,
        nextStep: asStr(e.raw.nextStep),
        blocker: asStr(e.raw.blocker),
        doneCriteria: asStr(e.raw.doneCriteria),
        instances: e.instances,
      }));
    for (const e of b.entries) {
      for (const l of asArr(e.raw.layers).filter(isObj)) {
        const extra: Record<string, string> = {};
        for (const [k, v] of Object.entries(l)) {
          if (!['layer', 'stage', 'status', 'statusLabel', 'decision', 'owner', 'note', 'paths'].includes(k)) {
            const s = short(v, 1200);
            if (s) extra[k] = s;
          }
        }
        const lv: LayerView = {
          entryId: e.id,
          layer: asStr(l.layer) ?? '?',
          stage: asStr(l.stage),
          status: asStr(l.status),
          statusLabel: asStr(l.statusLabel),
          decision: asStr(l.decision),
          owner: asStr(l.owner),
          note: asStr(l.note),
          files: asArr(l.paths)
            .map((o) => refFromObj(ctx, o, `registry:${e.id}`))
            .filter((r): r is FileRef => Boolean(r)),
        };
        if (Object.keys(extra).length) lv.extra = extra;
        page.layers.push(lv);
        if (lv.status === accepted) {
          page.statusWarnings.push(`Слой «${lv.layer}» (${e.id}) имеет статус «${lv.status}», а по правилам реестра слой не может быть художественно принят.`);
        }
        if (lv.status && !opts.vocabNames.includes(lv.status)) {
          page.statusWarnings.push(`Статус слоя «${lv.layer}» вне словаря: «${lv.status}».`);
        }
      }
    }
    for (const po of b.pathObjs) {
      const p = asStr(po.obj.path)!;
      if (!/\.md$/i.test(p) || !p.startsWith(`${SOURCES.evidence}/`)) continue;
      const file = makeRef(ctx, p, { role: asStr(po.obj.role), origin: `registry:${po.entryId}` });
      const text = file.exists ? ctx.cache.readText(absOf(ctx, file.path), 64 * 1024) : undefined;
      const act: ActView = {
        file,
        title: text ? mdTitle(text) : undefined,
        decision: text ? mdDecision(text) : undefined,
        entryId: po.entryId,
        acceptance: po.where === 'acceptanceEvidence',
      };
      if (!page.acts.some((a) => a.file.path === act.file.path)) page.acts.push(act);
      if (act.acceptance) page.acceptanceEvidence.push(file);
    }
    for (const e of b.entries) {
      if (e.status && !opts.vocabNames.includes(e.status)) page.statusWarnings.push(`Статус ${e.id} вне словаря: «${e.status}».`);
      if (e.status === accepted && asArr(e.raw.acceptanceEvidence).length === 0) {
        page.statusWarnings.push(`${e.id}: статус «${accepted}» без acceptanceEvidence — не считать принятым.`);
      }
      if (e.parent && opts.byId.has(e.parent) && rank(e.status) > rank(opts.byId.get(e.parent)!.status)) {
        page.statusWarnings.push(`${e.id}: статус выше родителя ${e.parent} (нарушение правила реестра).`);
      }
    }

    buildModels(ctx, b);
    if (page.kind === 'character') {
      page.rig = buildRig(ctx, b, opts.rigContract);
      page.clips = buildClips(ctx, b, opts.clips, opts.vocab, opts.clipManifest, opts.validationSummary);
      page.videoRefs = buildVideoRefs(ctx, b, opts.refManifests, opts.ledgerEntries);
      page.videoToMotion = buildV2M(ctx, b, opts.v2mText, opts.vocab);
      page.sounds = buildSounds(ctx, b, opts.soundFiles, opts.cueRows, opts.audio);
    }
    page.credits = buildPageCredits(b, opts.ledgerEntries, opts.attributed);
    page.latestLayer = latestLayerOf(page.layers, page.id, page.status);
    page.ueLayers = collectCharacterUeLayers(opts.overviewHelpers, b, opts.clips, opts.mentionIndex);
    discoverNotes(b);
    const mt = Math.max(0, ...b.files.map((f) => f.mtimeMs), ...b.runs.map((r) => (r.lastModified ? Date.parse(r.lastModified) : 0)));
    if (mt > 0) page.lastModified = isoTime(mt);
  }
}
