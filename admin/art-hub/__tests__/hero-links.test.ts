import { afterAll, beforeAll, describe, expect, it } from 'vitest';
import { aggregate, ArtHubAggregator } from '../aggregate';
import type { ArtHubData } from '../types';
import { heroFigures, heroLinkSummary } from '../vite-plugin';
import { HERO, makeFixtureRepo, type FixtureRepo } from './fixture-repo';

const PNG = Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a, 1, 2, 3]);

describe('hero-links: art-hub figures ↔ admin Heroes', () => {
  let repo: FixtureRepo;
  let data: ArtHubData;

  beforeAll(() => {
    repo = makeFixtureRepo();
    const w = repo.write;
    w(`art/pipeline-candidates/${HERO}/asset-card.yaml`, `ASSET_ID: ${HERO}\nCONTENT_KEY: hero\nKEY: Hero\nROLE: hero\n`);
    w('art/imagegen/concept-hero-codex/design/hero-front.png', PNG);
    w('art/imagegen/concept-pal-codex/design/pal-front.png', PNG);
    w('art/imagegen/concept-loner-codex/design/loner-front.png', PNG);
    w(
      'docs/art-pipeline/hero-links.json',
      JSON.stringify({
        links: {
          pal: { hero: 'The Hero', role: 'sidekick', note: 'в БД помощник — Pals' },
          hero: { hero: 'The Hero', role: 'hero' },
          broken: { role: 'hero' },
        },
      }),
    );
    data = aggregate(repo.root);
  });
  afterAll(() => repo.cleanup());

  it('attaches heroLink to linked figures only', () => {
    const byKey = new Map(data.lookdev.heroes.map((h) => [h.key, h]));
    expect(byKey.get('hero')?.heroLink).toEqual({ hero: 'The Hero', role: 'hero', note: undefined });
    expect(byKey.get('pal')?.heroLink?.role).toBe('sidekick');
    expect(byKey.get('loner')?.heroLink).toBeUndefined();
    expect(data.lookdev.heroLinksFile?.path).toBe('docs/art-pipeline/hero-links.json');
  });

  it('groups figures by Hero.name, hero before sidekicks', () => {
    const { heroes } = heroLinkSummary(data);
    expect(Object.keys(heroes)).toEqual(['the hero']);
    expect(heroes['the hero']!.map((f) => [f.key, f.role])).toEqual([
      ['hero', 'hero'],
      ['pal', 'sidekick'],
    ]);
    expect(heroes['the hero']![1]!.note).toBe('в БД помощник — Pals');
  });

  it('returns full views for one hero, case-insensitive; unknown name → empty', () => {
    const one = heroFigures(data, 'THE HERO');
    expect(one.figures.map((f) => f.key)).toEqual(['hero', 'pal']);
    expect(one.summary[0]!.thumb?.path).toMatch(/hero-front\.png$/);
    expect(heroFigures(data, 'Nobody').figures).toEqual([]);
    expect(heroFigures(data, '').figures).toEqual([]);
  });
});

describe('game figure assignments in ArtHub', () => {
  it('keeps both Wukong bindings, shows Jekyll’s match alias, and refreshes after a game config edit', () => {
    const repo = makeFixtureRepo();
    try {
      repo.write('docs/art-pipeline/hero-links.json', JSON.stringify({ links: {
        'sun-wukong': { hero: 'Sun Wukong', role: 'hero' },
        'dr-jekyll': { hero: 'Jekyll & Hyde', role: 'hero' },
        'mr-hyde': { hero: 'Jekyll & Hyde', role: 'hero' },
      } }));
      const registry = 'unreal/Unmatched/Config/Heroes/S08HeroesV2.json';
      const preview = 'docs/art-pipeline/evidence/miniatures/marmoreal/K2-SunWukong.png';
      repo.write(preview, PNG);
      const fighters = [
        { key: 'SunWukong', fighterName: 'Sun Wukong', artHubAssetId: 'ASSET-SUN-WUKONG-001', budgetUU: 84, figureTopUU: 55,
          artHubPreview: preview },
        { key: 'SunWukongClone', fighterName: 'Clones', artHubAssetId: 'ASSET-SUN-WUKONG-001', budgetUU: 72, figureTopUU: 45,
          artHubPreview: 'docs/art-pipeline/evidence/../K2-Clones.png' },
        { key: 'DrJekyll', fighterName: 'Dr. Jekyll', artHubAssetId: 'ASSET-DR-JEKYLL-001', budgetUU: 84, figureTopUU: 55,
          gameplayAlias: 'Jekyll & Hyde' },
        { key: 'MrHyde', fighterName: 'Mr. Hyde', artHubAssetId: 'ASSET-MR-HYDE-001', budgetUU: 84, figureTopUU: 55,
          gameplayVariantOf: 'DrJekyll' },
      ].map((fighter) => ({ ...fighter, stage: 'TabletopMetal' }));
      const writeRegistry = () => repo.write(registry, JSON.stringify({ schemaVersion: 1, fighters }));
      writeRegistry();
      const aggregator = new ArtHubAggregator(repo.root);
      const first = aggregator.get();
      const wukong = heroLinkSummary(first).heroes['sun wukong']?.[0]?.gameAssignments;
      expect(wukong?.map(({ key, gameplayVariantOf }) => [key, gameplayVariantOf])).toEqual([
        ['SunWukong', undefined],
        ['SunWukongClone', undefined],
      ]);
      expect(wukong?.[0]?.preview).toMatchObject({ path: preview, kind: 'image', servable: true });
      expect(wukong?.[1]?.preview).toBeUndefined();
      expect(wukong?.[1]?.scale).toBeCloseTo(1.6);

      const jekyll = heroFigures(first, 'Jekyll & Hyde');
      expect(jekyll.figures[0]?.gameAssignments?.[0]).toMatchObject({ gameplayAlias: 'Jekyll & Hyde', stage: 'TabletopMetal' });
      expect(jekyll.summary[1]?.gameAssignments?.[0]).toMatchObject({ gameplayVariantOf: 'DrJekyll', stage: 'TabletopMetal' });
      expect(first.lookdev.heroes.find((figure) => figure.key === 'hero')?.gameAssignments).toBeUndefined();
      expect(aggregator.get().fingerprint).toBe(first.fingerprint);

      fighters[1]!.budgetUU = 67.5;
      writeRegistry();
      const second = aggregator.get();
      expect(second.fingerprint).not.toBe(first.fingerprint);
      expect(heroLinkSummary(second).heroes['sun wukong']?.[0]?.gameAssignments?.[1]?.scale).toBe(1.5);
    } finally {
      repo.cleanup();
    }
  });
});
