import type { PlanTaskView, PlanView } from '../types';
import { OVERVIEW_SOURCES, abs, asArr, asStr, isObj, refOrText, strList, type OverviewHelpers } from './shared';

export function buildPlan(h: OverviewHelpers): PlanView {
  const rel = OVERVIEW_SOURCES.planStatus;
  const file = h.makeRef(rel, { role: 'статус плана (трек plan)' });
  const view: PlanView = { file, exists: file.exists === true, sources: [], tasks: [], waves: [], statusCounts: [] };
  if (!view.exists) return view;
  const res = h.cache.readJson(abs(h, rel));
  if (res.error || !isObj(res.value)) {
    view.error = res.error ?? 'ожидался JSON-объект';
    h.warnings.push(`Не удалось разобрать ${rel}: ${view.error} (файл, возможно, дописывается)`);
    return view;
  }
  const d = res.value;
  view.schema = asStr(d.schema);
  view.generated = asStr(d.generated);
  view.head = asStr(d.head);
  if (view.schema && !/^unmatched-plan-status\//.test(view.schema)) {
    h.warnings.push(`${rel}: неизвестная схема «${view.schema}» — показано как есть`);
  }
  for (const s of asArr(d.sources).filter(isObj)) {
    const p = asStr(s.path);
    view.sources.push({
      id: asStr(s.id) ?? p ?? '?',
      path: p ?? '',
      title: asStr(s.title),
      file: p ? refOrText(h, p, asStr(s.title)) : undefined,
    });
  }
  const accepted = h.vocabNames[h.vocabNames.length - 1];
  const counts = new Map<string, number>();
  for (const t of asArr(d.tasks).filter(isObj)) {
    const id = asStr(t.id) ?? '?';
    const status = asStr(t.status) ?? '—';
    const artStatus = asStr(t.art_status) ?? null;
    const evidence = strList(t.evidence).map((p) => refOrText(h, p));
    const warnings: string[] = [];
    if (artStatus && h.vocabNames.length && !h.vocabNames.includes(artStatus)) {
      warnings.push(`арт-статус «${artStatus}» вне словаря реестра`);
    }
    if (
      artStatus &&
      artStatus === accepted &&
      !evidence.some((e) => /^docs\/game-design\/evidence\/(ART|GD)-/.test(e.path) && /\.md$/i.test(e.path) && e.exists)
    ) {
      warnings.push(`«${accepted}» без акта приёмки docs/game-design/evidence/(ART|GD)-…/*.md — не считать принятым`);
    }
    const missing = evidence.filter((e) => e.exists === false).map((e) => e.path);
    if (missing.length) {
      warnings.push(
        `нет файлов доказательств: ${missing.slice(0, 5).join(', ')}${missing.length > 5 ? ` и ещё ${missing.length - 5}` : ''}`,
      );
    }
    const task: PlanTaskView = {
      id,
      title: asStr(t.title) ?? id,
      track: asStr(t.track),
      source: asStr(t.source),
      status,
      artStatus,
      evidence,
      next: asStr(t.next),
      blocker: asStr(t.blocker) ?? null,
      assets: strList(t.assets),
      updated: asStr(t.updated),
      warnings,
    };
    view.tasks.push(task);
    counts.set(status, (counts.get(status) ?? 0) + 1);
  }
  const order = ['in_progress', 'blocked', 'open', 'done', 'superseded'];
  view.statusCounts = [...counts.entries()]
    .map(([status, count]) => ({ status, count }))
    .sort((a, b) => (order.indexOf(a.status) + 1 || 99) - (order.indexOf(b.status) + 1 || 99));
  for (const w of asArr(d.waves).filter(isObj)) {
    view.waves.push({ id: asStr(w.id) ?? '?', title: asStr(w.title), status: asStr(w.status), tasks: strList(w.tasks) });
  }
  return view;
}
