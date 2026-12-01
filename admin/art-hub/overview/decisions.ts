import { stripMd } from '../fs-utils';
import type { DecisionView } from '../types';
import { OVERVIEW_SOURCES, abs, cut, docView, type OverviewHelpers } from './shared';

export function buildDecisions(h: OverviewHelpers): DecisionView[] {
  const prefix = `${OVERVIEW_SOURCES.decisions}/`;
  const out: DecisionView[] = [];
  for (const f of h.watched) {
    if (!f.rel.startsWith(prefix) || !/\.md$/i.test(f.rel) || f.rel.slice(prefix.length).includes('/')) continue;
    const dv: DecisionView = docView(h, f.rel, 'журнал решений');
    const text = h.cache.readText(abs(h, f.rel), 64 * 1024);
    const origin = text
      ?.split(/\r?\n/)
      .map((l) => l.trim())
      .find((l) => /^\*\*Происхождение\.?\*\*/.test(l) || /^Происхождение[.:]/.test(l));
    if (origin) dv.origin = cut(stripMd(origin), 500);
    out.push(dv);
  }
  return out.sort((a, b) => (b.date ?? '').localeCompare(a.date ?? '') || a.file.path.localeCompare(b.file.path));
}
