import path from 'node:path';
import { isoTime, kindFromPath, listDirs } from '../fs-utils';
import type { LedgerEntry, VideoCueView, VideoRefSection, VideoSuitability, VideoTakeView } from '../types';
import {
  SOURCES,
  STANDARD_CLIPS,
  absOf,
  asArr,
  asNum,
  asObj,
  asStr,
  cleanPath,
  flatStrings,
  flatText,
  isObj,
  makeRef,
  pickPrims,
  readJson,
  strList,
  type Ctx,
  type J,
  type PageBuild,
} from './context';

/** A manifest record of one take. A flat clips[] entry (P1 shape) is take 1 of its cue. */
interface TakeRecord {
  n: number;
  rec: J;
  where: string;
}

/** Every manifest record of one cue, merged from clips[], assets[].clips[] and retakes[]. */
interface CueRecord {
  cue: string;
  takes: Map<number, TakeRecord>;
  /** explicit selection (selectedTake, clips[].retakes.selectedTake); later sources win */
  selectedTake?: number;
  requiredMvp?: boolean;
  where: string[];
}

const CUE_DIR = /^[A-Z]{2,5}-[A-Za-z0-9]+/;
const TAKE_DIR = /^take(\d+)$/i;
const CUE_TOKEN = /\b([A-Z]{2,5})-[A-Z][A-Za-z]+/g;
const TOP_BUDGET_KEYS = ['limitSyntxTokens', 'spentSyntxTokens', 'spentStatus', 'balanceEnd', 'clipLimit', 'clipsGenerated', 'note'];

/**
 * Accepts both manifest shapes:
 *  - flat clip (top-level clips[] of P1): the object itself is a take (take 1 unless `take` says otherwise),
 *    `retakes.selectedTake` points at the chosen retake;
 *  - clip with takes[] (assets[].clips[], retakes[]): `selectedTake`, takes[].take / selected.
 */
function ingestCueRecord(into: Map<string, CueRecord>, c: J, where: string): void {
  const cue = asStr(c.cue);
  if (!cue) return;
  let r = into.get(cue);
  if (!r) {
    r = { cue, takes: new Map(), where: [] };
    into.set(cue, r);
  }
  const label = `${where}[${cue}]`;
  if (!r.where.includes(label)) r.where.push(label);
  if (typeof c.requiredMvp === 'boolean') r.requiredMvp = c.requiredMvp;
  const sel = asNum(c.selectedTake) ?? asNum(asObj(c.retakes).selectedTake);
  if (sel !== undefined) r.selectedTake = sel;
  const takes = asArr(c.takes).filter(isObj);
  if (takes.length) {
    takes.forEach((t, i) => {
      const n = asNum(t.take) ?? i + 1;
      r!.takes.set(n, { n, rec: t, where: `${label}.takes[take${n}]` });
    });
  } else if (isObj(c.output) || isObj(c.suitabilityVideoToMotion) || isObj(c.assessment)) {
    const n = asNum(c.take) ?? 1;
    r.takes.set(n, { n, rec: c, where: label });
  }
}

function selectedTakeOf(r: CueRecord): number | undefined {
  if (r.selectedTake !== undefined) return r.selectedTake;
  const flagged = [...r.takes.values()].filter((t) => t.rec.selected === true).map((t) => t.n);
  return flagged.length ? Math.max(...flagged) : undefined;
}

function suitabilityOf(rec: J): VideoSuitability | undefined {
  const s = rec.suitabilityVideoToMotion;
  if (typeof s === 'string') return { verdict: s };
  if (!isObj(s) || !Object.keys(s).length) return undefined;
  return { verdict: asStr(s.verdict), status: asStr(s.status), basis: asStr(s.basis) };
}

function applyTakeRecord(take: VideoTakeView, tr: TakeRecord | undefined, sel: number | undefined): void {
  if (sel !== undefined) take.selected = take.takeNo === sel;
  if (!tr) return;
  const t = tr.rec;
  take.manifestRecord = tr.where;
  take.manifestStatus = asStr(t.status);
  take.suitability = suitabilityOf(t);
  take.briefFit = isObj(t.briefFit) ? (asStr(t.briefFit.text) ?? flatText(t.briefFit, 600)) : flatText(t.briefFit, 600);
  take.whyThisTake = flatText(t.whyThisTake, 600);
  take.motionSummary = flatText(t.motionSummary, 1200);
  if (isObj(t.assessment)) take.assessment = flatStrings(t.assessment, 1200);
  take.briefDeviation = flatText(t.briefDeviation, 1500);
  take.retryProposal = flatText(t.retryProposal, 1500);
}

function stepsOf(ns: unknown): string[] {
  return isObj(ns) ? strList(ns.items) : strList(ns);
}

/** Model label and cost from a take's manifest record, where the ledger gave none. */
function applyRecordModelCost(take: VideoTakeView, rec: J): void {
  if (!take.model) {
    const params = asObj(rec.parameters);
    take.model =
      asStr(rec.modelLabel) ??
      ([asStr(rec.service), asStr(params.version) ? `v${params.version}` : undefined, asStr(params.mode)].filter(Boolean).join(' ') || undefined);
  }
  if (!take.cost) {
    const cost = asObj(rec.cost);
    const tokens = asNum(cost.syntxTokens);
    if (tokens !== undefined || asNum(cost.balanceBefore) !== undefined) {
      take.cost = { tokens, balanceBefore: asNum(cost.balanceBefore), balanceAfter: asNum(cost.balanceAfter), source: 'манифест' };
    }
  }
}

function cueOrder(a: string, b: string): number {
  const ia = STANDARD_CLIPS.findIndex((c) => a.endsWith(`-${c}`));
  const ib = STANDARD_CLIPS.findIndex((c) => b.endsWith(`-${c}`));
  return (ia < 0 ? 99 : ia) - (ib < 0 ? 99 : ib) || a.localeCompare(b);
}

/** «Пригодность …» line for the video→skeleton reference stage. */
export function suitabilityLine(vc: VideoCueView): string {
  if (vc.suitability) {
    const from = vc.suitabilityFrom ? ` (${vc.suitabilityFrom})` : '';
    const st = vc.manifestStatus ? `; статус: ${vc.manifestStatus}` : '';
    return `Пригодность${from}: ${vc.suitability.verdict ?? '—'}${st}`;
  }
  const perTake = vc.takes.filter((t) => t.suitability?.verdict).map((t) => `${t.take} — ${t.suitability!.verdict}`);
  if (perTake.length) return `Пригодность по дублям (${vc.suitabilityNote ?? 'выбранный дубль не указан'}): ${perTake.join('; ')}`;
  if (vc.manifestRecords.length) return `Пригодность: ${vc.suitabilityNote ?? 'в записи манифеста нет оценки'}`;
  return 'Пригодность: не оценивалась (записи в манифесте видео-референсов нет)';
}

export function buildVideoRefs(
  ctx: Ctx,
  b: PageBuild,
  manifests: { rel: string; data: J }[],
  ledger: LedgerEntry[],
): VideoRefSection {
  const id = b.page.id;
  const section: VideoRefSection = { manifestScopes: [], nextSteps: [], seriesNextSteps: [], cues: [] };
  const base = `${SOURCES.animationRefs}/${id}`;
  const cueDirs = listDirs(ctx.root, base).filter((d) => CUE_DIR.test(d));
  const records = new Map<string, CueRecord>();

  // retakes[] entries carry no assetId today: they belong to this page when their cue does
  const retakeBelongs = (r: J): boolean => {
    if (asStr(r.assetId)) return r.assetId === id;
    const cue = asStr(r.cue);
    if (!cue) return false;
    if (cueDirs.includes(cue) || records.has(cue)) return true;
    if (b.page.cuePrefix && cue.startsWith(`${b.page.cuePrefix}-`)) return true;
    return asArr(r.takes)
      .filter(isObj)
      .some((t) => (asStr(asObj(t.output).path) ?? '').includes(`/${id}/`));
  };

  const seriesSteps: string[] = [];
  for (const m of manifests) {
    const d = m.data;
    const scopes: string[] = [];
    if (asStr(d.assetId) === id || m.rel.includes(`/${id}/`)) {
      for (const c of asArr(d.clips).filter(isObj)) ingestCueRecord(records, c, 'clips');
      scopes.push('верхний уровень (assetId, clips[])');
      section.overallStatus ??= asStr(d.overallStatus);
      const budget = pickPrims(asObj(d.budget), TOP_BUDGET_KEYS);
      if (!section.budget && Object.keys(budget).length) {
        section.budget = budget;
        section.budgetLabel = 'бюджет верхнего уровня манифеста (budget)';
      }
      if (!section.nextSteps.length) section.nextSteps = stepsOf(d.nextSteps);
    }
    const asset = asArr(d.assets)
      .filter(isObj)
      .find((a) => asStr(a.assetId) === id);
    if (asset) {
      for (const c of asArr(asset.clips).filter(isObj)) ingestCueRecord(records, c, `assets[${id}].clips`);
      for (const r of asArr(asset.retakes).filter(isObj)) ingestCueRecord(records, r, `assets[${id}].retakes`);
      scopes.push(`assets[${id}]`);
      section.overallStatus ??= asStr(asset.status);
      const budget = pickPrims(asObj(asset.budget));
      if (!section.budget && Object.keys(budget).length) {
        section.budget = budget;
        section.budgetLabel = `бюджет персонажа (assets[${id}].budget)`;
      }
      if (!section.nextSteps.length) section.nextSteps = stepsOf(asset.nextSteps);
    }
    const retakes = asArr(d.retakes).filter(isObj).filter(retakeBelongs);
    for (const r of retakes) ingestCueRecord(records, r, 'retakes');
    if (retakes.length) scopes.push(`retakes[] (${retakes.map((r) => asStr(r.cue) ?? '?').join(', ')})`);
    if (!scopes.length) continue;

    if (!section.manifest) section.manifest = makeRef(ctx, m.rel, { role: 'манифест видео-референсов' });
    const own = section.manifest.path === m.rel;
    section.manifestScopes.push(...scopes.map((s) => (own ? s : `${m.rel}: ${s}`)));
    const all = pickPrims(asObj(d.budgetAll));
    if (!section.budgetAll && Object.keys(all).length) section.budgetAll = all;
    seriesSteps.push(...stepsOf(asObj(d.heroSeries).nextSteps));
  }

  // series-wide steps: keep general ones and those naming this character's cues
  const prefixes = new Set<string>([...cueDirs, ...records.keys()].map((c) => c.split('-')[0]!));
  if (b.page.cuePrefix) prefixes.add(b.page.cuePrefix);
  for (const s of seriesSteps) {
    const named = [...s.matchAll(CUE_TOKEN)].map((x) => x[1]!);
    if ((!named.length || named.some((p) => prefixes.has(p))) && !section.nextSteps.includes(s) && !section.seriesNextSteps.includes(s)) {
      section.seriesNextSteps.push(s);
    }
  }

  const cues = new Set<string>([...cueDirs, ...records.keys()]);
  for (const cue of [...cues].sort(cueOrder)) {
    const dir = `${base}/${cue}`;
    const rec = records.get(cue);
    const sel = rec ? selectedTakeOf(rec) : undefined;
    const cv: VideoCueView = { cue, takes: [], manifestRecords: rec?.where ?? [] };
    if (rec) {
      const recs = [...rec.takes.values()].sort((x, y) => x.n - y.n);
      cv.requiredMvp = rec.requiredMvp;
      cv.cueRef = recs.map((t) => asStr(t.rec.cueRef)).find(Boolean);
      if (sel !== undefined) cv.selectedTake = `take${sel}`;
      const verdictRec = sel !== undefined ? rec.takes.get(sel) : recs.length === 1 ? recs[0] : undefined;
      if (verdictRec) {
        cv.manifestStatus = asStr(verdictRec.rec.status);
        const s = suitabilityOf(verdictRec.rec);
        if (s) {
          cv.suitability = s;
          cv.suitabilityFrom = sel !== undefined ? `take${sel} — выбранный дубль` : `take${verdictRec.n} — единственный дубль с записью`;
        } else {
          cv.suitabilityNote = `в записи take${verdictRec.n} нет оценки пригодности (suitabilityVideoToMotion)`;
        }
      } else if (sel !== undefined) {
        cv.suitabilityNote = `в манифесте выбран take${sel}, но записи этого дубля нет`;
      } else if (recs.length > 1) {
        cv.suitabilityNote = 'выбранный дубль в манифесте не указан — оценки по дублям ниже';
      } else {
        cv.suitabilityNote = 'в записи манифеста нет ни одного дубля с оценкой';
      }
      cv.manifestStatus ??= recs.map((t) => asStr(t.rec.status)).find(Boolean);
    }

    const takeDirs = [
      { n: 1, dir },
      ...listDirs(ctx.root, dir)
        .map((d) => ({ d, m: TAKE_DIR.exec(d) }))
        .filter((x) => x.m)
        .map((x) => ({ n: Number(x.m![1]), dir: `${dir}/${x.d}` })),
    ];
    const seen = new Set<number>();
    for (const td of takeDirs) {
      if (seen.has(td.n)) continue;
      const own = [...ctx.files.values()].filter((f) => path.posix.dirname(f.rel) === td.dir);
      const kf = [...ctx.files.values()].filter((f) => path.posix.dirname(f.rel) === `${td.dir}/keyframes` && kindFromPath(f.rel) === 'image');
      const video = own.find((f) => kindFromPath(f.rel) === 'video');
      const sheet = own.find((f) => /contact-sheet/i.test(f.rel) && kindFromPath(f.rel) === 'image');
      const prompt = own.find((f) => /prompt\.txt$/i.test(f.rel));
      const analysis = own.find((f) => /analysis\.json$/i.test(f.rel));
      if (!video && !sheet && !prompt && !analysis && kf.length === 0) continue;
      seen.add(td.n);
      const take: VideoTakeView = {
        take: `take${td.n}`,
        takeNo: td.n,
        dir: td.dir,
        keyframes: kf.sort((x, y) => x.rel.localeCompare(y.rel)).map((f) => makeRef(ctx, f.rel)),
      };
      if (video) take.video = makeRef(ctx, video.rel, { role: 'видео-референс' });
      if (sheet) take.contactSheet = makeRef(ctx, sheet.rel, { role: 'контакт-лист' });
      if (prompt) {
        take.promptFile = makeRef(ctx, prompt.rel);
        take.prompt = ctx.cache.readText(absOf(ctx, prompt.rel), 8 * 1024)?.trim();
      }
      if (analysis) {
        take.analysisFile = makeRef(ctx, analysis.rel, { role: 'замеры analyze_video_ref.py' });
        const sum = asObj(readJson(ctx, analysis.rel)?.summary);
        const a: Record<string, string | number> = {};
        for (const k of ['frames', 'width', 'height', 'border_mad_max', 'base_center_x_range_px', 'base_bottom_y_range_px', 'motion_mad_max']) {
          const v = sum[k];
          if (typeof v === 'number' || typeof v === 'string') a[k] = v;
        }
        if (Array.isArray(sum.fg_touches_edge_frames)) a.fg_touches_edge_frames = sum.fg_touches_edge_frames.length;
        if (Object.keys(a).length) take.analysis = a;
      }
      const lm = Math.max(0, ...own.map((f) => f.mtimeMs));
      if (lm) take.lastModified = isoTime(lm);
      const tr = rec?.takes.get(td.n);
      applyTakeRecord(take, tr, sel);
      const le = ledger.find((e) => e.service === 'syntx' && e.ref && cleanPath(e.ref) === td.dir);
      if (le) {
        take.model = le.model;
        take.cost = { tokens: -le.delta, balanceBefore: le.balanceBefore, balanceAfter: le.balanceAfter, source: 'credits-ledger' };
      }
      if (tr) applyRecordModelCost(take, tr.rec);
      if (!take.model && video) {
        const m = /_(kling\d+|seedance[0-9a-z]+|hailuo[0-9a-z]*|veo[0-9a-z]*|wan[0-9a-z]*|runway[0-9a-z]*)_/i.exec(video.rel);
        if (m) take.model = `${m[1]} (по имени файла)`;
      }
      cv.takes.push(take);
    }
    // takes described in the manifest whose folder was not found (moved, not synced yet)
    for (const tr of rec?.takes.values() ?? []) {
      if (seen.has(tr.n)) continue;
      const outPath = asStr(asObj(tr.rec.output).path);
      const take: VideoTakeView = {
        take: `take${tr.n}`,
        takeNo: tr.n,
        dir: outPath ? path.posix.dirname(cleanPath(outPath)) : tr.n === 1 ? dir : `${dir}/take${tr.n}`,
        keyframes: asArr(tr.rec.keyframes)
          .filter(isObj)
          .map((k) => asStr(k.path))
          .filter((p): p is string => !!p)
          .map((p) => makeRef(ctx, p))
          .filter((r) => r.exists),
      };
      if (outPath) {
        const ref = makeRef(ctx, outPath, { role: 'видео-референс' });
        if (ref.exists) take.video = ref;
        else take.missingVideo = ref.path;
      }
      const sheet = asStr(tr.rec.contactSheet);
      if (sheet) {
        const ref = makeRef(ctx, sheet, { role: 'контакт-лист' });
        if (ref.exists) take.contactSheet = ref;
      }
      applyTakeRecord(take, tr, sel);
      applyRecordModelCost(take, tr.rec);
      cv.takes.push(take);
    }
    cv.takes.sort((x, y) => x.takeNo - y.takeNo);
    section.cues.push(cv);
  }
  return section;
}
