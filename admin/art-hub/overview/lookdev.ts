import path from 'node:path';
import { kindFromPath } from '../fs-utils';
import { normalizeRelPath } from '../path-guard';
import type { GameFigureAssignment, HeroLink, LookdevHeroView, LookdevOverview, LookdevSheet } from '../types';
import { buildAcceptanceCards, buildConceptPackages } from './concepts';
import { OVERVIEW_SOURCES, asArr, asNum, asObj, asStr, docView, heroSlug, type OverviewHelpers } from './shared';

const UE_SHEET_RE = /^art\/pipeline-candidates\/([^/]+)\/([^/]+)\/review\/([^/]+)\/[^/]*lookdev-sheet[^/]*\.(jpg|jpeg|png)$/i;
const BLENDER_SHEET_RE = /^art\/pipeline-candidates\/([^/]+)\/([^/]+)\/preview\/((ld_sheet|compare-ld|ld_concept_zones)[^/]*)\.(jpg|jpeg|png)$/i;

/** docs/art-pipeline/hero-links.json: look-dev key → admin Hero.name + role. */
export function readHeroLinks(h: OverviewHelpers): Map<string, HeroLink> {
  const out = new Map<string, HeroLink>();
  for (const [key, raw] of Object.entries(asObj(h.readJson(OVERVIEW_SOURCES.heroLinks)?.links))) {
    const o = asObj(raw);
    const hero = asStr(o.hero);
    if (!hero) continue;
    out.set(key, { hero, role: o.role === 'sidekick' ? 'sidekick' : 'hero', note: asStr(o.note) });
  }
  return out;
}

function readGameAssignments(h: OverviewHelpers): Map<string, GameFigureAssignment[]> {
  const byAsset = new Map<string, GameFigureAssignment[]>();
  const registry = h.readJson(OVERVIEW_SOURCES.gameFighters);
  if (registry?.schemaVersion !== 1) return byAsset;
  for (const raw of asArr(registry.fighters)) {
    const { artHubAssetId, artHubPreview, key, stage, fighterName, gameplayAlias, gameplayVariantOf, budgetUU, figureTopUU } = asObj(raw);
    if (typeof artHubAssetId !== 'string' || !/^ASSET-[A-Z0-9-]+-\d+$/.test(artHubAssetId)) continue;
    if (typeof key !== 'string' || !key || typeof stage !== 'string' || !stage || typeof fighterName !== 'string' || !fighterName) continue;
    if (gameplayAlias !== undefined && (typeof gameplayAlias !== 'string' || !gameplayAlias)) continue;
    if (gameplayVariantOf !== undefined && (typeof gameplayVariantOf !== 'string' || !gameplayVariantOf)) continue;
    // Match the game's float inputs and the clamp in S08HeroesV2::FigureScale.
    const budget = Math.fround(asNum(budgetUU) ?? 0);
    const top = Math.fround(asNum(figureTopUU) ?? 0);
    if (!Number.isFinite(budget) || budget <= 0 || !Number.isFinite(top) || top <= 0) continue;
    const scale = Math.min(2, Math.max(0.5, Math.fround(budget / top)));
    const previewPath = normalizeRelPath(artHubPreview);
    const preview =
      previewPath?.startsWith('docs/art-pipeline/evidence/') && /\/K2-[^/]+\.png$/i.test(previewPath)
        ? h.makeRef(previewPath, { role: 'кадр на доске K2' })
        : undefined;
    const assignment = { key, stage, fighterName, scale, gameplayAlias, gameplayVariantOf, preview: preview?.servable ? preview : undefined };
    const assignments = byAsset.get(artHubAssetId);
    if (assignments) assignments.push(assignment);
    else byAsset.set(artHubAssetId, [assignment]);
  }
  return byAsset;
}

export function buildLookdev(h: OverviewHelpers, pages: { id: string; shortName: string }[]): LookdevOverview {
  const conceptRoot = OVERVIEW_SOURCES.conceptRoot;
  const conceptFiles = h.watched.filter((f) => f.rel.startsWith(`${conceptRoot}/`));
  const conceptDirs = new Set(conceptFiles.map((f) => f.rel.slice(conceptRoot.length + 1).split('/')[0]!).filter((d) => d && d !== 'reference'));
  const acceptance = buildAcceptanceCards(h);
  const packages = buildConceptPackages(h, acceptance);
  const view: LookdevOverview = {
    conceptRoot,
    references: conceptFiles
      .filter((f) => f.rel.startsWith(`${conceptRoot}/reference/`) && kindFromPath(f.rel) === 'image')
      .map((f) => h.makeRef(f.rel, { role: 'эталон качества' })),
    heroes: [],
  };
  const heroLinks = readHeroLinks(h);
  const gameAssignments = readGameAssignments(h);
  if (heroLinks.size) view.heroLinksFile = h.makeRef(OVERVIEW_SOURCES.heroLinks, { role: 'связь фигур с Heroes' });
  const keys = new Map<string, { name: string; pageId?: string; gameAssetId?: string }>();
  for (const p of pages) keys.set(heroSlug(p.id), { name: p.shortName, pageId: p.id });
  for (const d of conceptDirs) if (!keys.has(d)) keys.set(d, { name: d });
  for (const k of packages.keys()) if (!keys.has(k)) keys.set(k, { name: k });
  for (const [assetId, assignments] of gameAssignments) {
    const key = heroSlug(assetId);
    const meta = keys.get(key) ?? { name: assignments[0]!.fighterName };
    keys.set(key, { ...meta, gameAssetId: assetId });
  }

  const ueSheets = new Map<string, LookdevSheet[]>();
  const blenderSheets = new Map<string, LookdevSheet[]>();
  const mtimeOf = new Map(h.watched.map((f) => [f.rel, f.mtimeMs]));
  for (const f of h.watched) {
    const u = UE_SHEET_RE.exec(f.rel);
    if (u) {
      const key = heroSlug(u[1]!);
      ueSheets.set(key, [...(ueSheets.get(key) ?? []), { run: u[2]!, iteration: u[3]!, file: h.makeRef(f.rel, { role: `${u[2]} · ${u[3]}` }) }]);
      continue;
    }
    const b = BLENDER_SHEET_RE.exec(f.rel);
    if (b) {
      const key = heroSlug(b[1]!);
      blenderSheets.set(key, [...(blenderSheets.get(key) ?? []), { run: b[2]!, iteration: 'preview', file: h.makeRef(f.rel, { role: `${b[2]} · ${b[3]}` }) }]);
    }
  }
  const newestFirst = (a: LookdevSheet, b: LookdevSheet) =>
    b.run.localeCompare(a.run) || (mtimeOf.get(b.file.path) ?? 0) - (mtimeOf.get(a.file.path) ?? 0) || b.iteration.localeCompare(a.iteration);

  for (const [key, meta] of keys) {
    const assetId = meta.pageId ?? packages.get(key)?.assetId ?? meta.gameAssetId ?? `ASSET-${key.toUpperCase()}-001`;
    const tokens = [key, ...key.split('-')].filter((t) => t.length >= 4);
    const concepts = conceptFiles
      .filter((f) => f.rel.startsWith(`${conceptRoot}/${key}/`) && kindFromPath(f.rel) === 'image')
      .map((f) => h.makeRef(f.rel, { role: `концепт ${path.posix.basename(f.rel).replace(/\.[^.]+$/, '')}` }));
    const promptsRel = `${conceptRoot}/${key}/prompts.md`;
    const docs = h.watched
      .filter((f) => new RegExp(`^docs/art-pipeline/${key.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}-lookdev[^/]*\\.md$`, 'i').test(f.rel))
      .map((f) => docView(h, f.rel, 'отчёт look-dev'));
    const evidenceSheets = h.watched
      .filter((f) => {
        const m = /^docs\/art-pipeline\/evidence\/([^/]+)\//.exec(f.rel);
        return m && tokens.some((t) => m[1]!.toLowerCase().includes(t)) && /sheet/i.test(f.rel) && kindFromPath(f.rel) === 'image';
      })
      .sort((a, b) => b.mtimeMs - a.mtimeMs)
      .slice(0, 24)
      .map((f) => h.makeRef(f.rel, { origin: 'evidence' }));
    const hero: LookdevHeroView = {
      key,
      name: meta.name,
      pageId: meta.pageId,
      concepts,
      conceptPrompts: mtimeOf.has(promptsRel) ? h.makeRef(promptsRel, { role: 'промпты концепта' }) : undefined,
      docs,
      ueSheets: (ueSheets.get(key) ?? []).sort(newestFirst),
      blenderSheets: (blenderSheets.get(key) ?? []).sort(newestFirst),
      evidenceSheets,
      conceptPackage: packages.get(key),
      acceptance: acceptance.get(assetId) ?? [],
      heroLink: heroLinks.get(key),
      gameAssignments: gameAssignments.get(assetId),
    };
    const empty =
      !concepts.length &&
      !hero.conceptPackage &&
      !hero.acceptance.length &&
      !docs.length &&
      !hero.ueSheets.length &&
      !hero.blenderSheets.length &&
      !evidenceSheets.length &&
      !hero.gameAssignments?.length;
    if (!empty) view.heroes.push(hero);
  }
  return view;
}
