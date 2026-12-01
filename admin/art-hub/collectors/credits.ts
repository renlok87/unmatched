import { pathTokens } from '../fs-utils';
import type { CreditsOverview, CreditsSection, LedgerEntry } from '../types';
import { asArr, asNum, asObj, asStr, emptyCredits, isObj, makeRef, type Ctx, type J, type PageBuild } from './context';

export function parseLedger(ledger: J | undefined): LedgerEntry[] {
  if (!ledger) return [];
  const out: LedgerEntry[] = [];
  const push = (service: LedgerEntry['service'], window: LedgerEntry['window'], e: J) => {
    const delta = asNum(e.delta);
    if (delta === undefined) return;
    out.push({
      service,
      window,
      time: asStr(e.historyTime) ?? asStr(e.observedAt) ?? asStr(e.time),
      op: asStr(e.op) ?? (asStr(e.cue) ? `генерация ${e.cue}` : undefined),
      delta,
      owner: asStr(e.owner),
      ref: asStr(e.ref),
      cue: asStr(e.cue),
      asset: asStr(e.asset),
      model: asStr(e.model),
      balanceBefore: asNum(e.balanceBefore),
      balanceAfter: asNum(e.balanceAfter),
      note: asStr(e.note),
    });
  };
  const tripo = asObj(ledger.tripo);
  asArr(asObj(tripo.preWindow).entries).filter(isObj).forEach((e) => push('tripo', 'pre', e));
  asArr(asObj(tripo.window).entries).filter(isObj).forEach((e) => push('tripo', 'window', e));
  const syntx = asObj(ledger.syntx);
  asArr(asObj(syntx.preWindow).entries).filter(isObj).forEach((e) => push('syntx', 'pre', e));
  asArr(asObj(syntx.window).entries).filter(isObj).forEach((e) => push('syntx', 'window', e));
  return out;
}

export function buildPageCredits(b: PageBuild, ledger: LedgerEntry[], attributed: Set<LedgerEntry>): CreditsSection {
  const c = emptyCredits();
  const id = b.page.id;
  const ids = new Set(b.entries.map((e) => e.id).concat(id));
  const prefix = b.page.cuePrefix ? `${b.page.cuePrefix}-` : undefined;
  const runDirs = b.runs.map((r) => r.dir);
  for (const e of ledger) {
    const tokens = pathTokens(e.ref);
    const hit =
      (e.asset && ids.has(e.asset)) ||
      (prefix && e.cue?.startsWith(prefix)) ||
      [...ids].some((x) => (e.ref ?? '').includes(x) || (e.owner ?? '').includes(x)) ||
      tokens.some((t) => b.refPaths.includes(t) || runDirs.some((d) => t === d || t.startsWith(`${d}/`)));
    if (!hit) continue;
    c.entries.push(e);
    attributed.add(e);
    if (e.delta < 0) {
      if (e.service === 'tripo') c.tripoSpent += -e.delta;
      else c.syntxSpent += -e.delta;
    }
  }
  c.entries.sort((a, b2) => (a.time ?? '').localeCompare(b2.time ?? ''));
  return c;
}

export function buildCreditsOverview(
  ctx: Ctx,
  ledger: J | undefined,
  rel: string | undefined,
  entries: LedgerEntry[],
  attributed: Set<LedgerEntry>,
): CreditsOverview {
  const tripo = asObj(ledger?.tripo);
  const tw = asObj(tripo.window);
  const syntx = asObj(ledger?.syntx);
  const sw = asObj(syntx.window);
  const pre = asObj(tripo.preWindow);
  const syntxEntries = entries.filter((e) => e.service === 'syntx');
  const lastSyntx = [...syntxEntries].reverse().find((e) => e.balanceAfter !== undefined);
  return {
    ledger: rel ? makeRef(ctx, rel, { role: 'единый журнал кредитов' }) : undefined,
    status: asStr(ledger?.status),
    tripo: {
      unit: asStr(tripo.unit) ?? 'Studio-кредиты',
      plan: asStr(tripo.plan),
      balanceStart: asNum(tw.balanceStart),
      balanceEnd: asNum(tw.balanceEndUi) ?? asNum(tw.balanceEnd),
      spent: asNum(tw.spent),
      limit: asNum(tw.limit),
      remaining: asNum(tw.remaining),
      preWindowSpent: (asNum(pre.spentArt004) ?? 0) + (asNum(pre.spentUnattributed) ?? 0),
      byTask: Object.entries(asObj(tw.byTask)).map(([task, v]) => ({ task, credits: asNum(v) ?? 0 })),
      limitNote: asStr(tw.limitNote),
    },
    syntx: {
      unit: asStr(syntx.unit) ?? 'токены SYNTX',
      plan: asStr(syntx.plan),
      balanceStart: asNum(sw.balanceStart),
      balanceEnd: asNum(sw.balanceEnd) ?? lastSyntx?.balanceAfter,
      spent: asNum(sw.spent),
      limit: asNum(sw.limit),
      remaining: asNum(sw.remaining),
      limitNote: asStr(sw.limitNote),
    },
    recent: entries
      .filter((e) => e.delta < 0)
      .map((e, i) => ({ e, i }))
      .sort((a, b) => (b.e.time ?? '').localeCompare(a.e.time ?? '') || b.i - a.i)
      .slice(0, 15)
      .map((x) => x.e),
    unattributed: entries.filter((e) => e.delta < 0 && !attributed.has(e)),
  };
}
