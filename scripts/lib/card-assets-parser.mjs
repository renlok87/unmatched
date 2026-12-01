// Shared scraped-hero card parser used by sync-card-assets.mjs and verify-card-asset-coverage.mjs (AUD-P1-15).
import fs from 'node:fs';
import path from 'node:path';

export const IMAGE_EXTENSIONS = ['.webp', '.png', '.jpg', '.jpeg'];

export function resolveValue(data, index) {
  if (index === null || index === undefined) return null;
  if (typeof index === 'number') return data[index] ?? null;
  return index;
}

export function slugify(value) {
  return String(value)
    .normalize('NFKD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/['’]/g, '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '');
}

export function parseRuImage(data, item) {
  const i18nData = resolveValue(data, item.i18n);
  if (!i18nData || typeof i18nData !== 'object') return null;
  const ruData = resolveValue(data, i18nData.ru);
  if (!ruData || typeof ruData !== 'object') return null;
  return resolveValue(data, ruData.image);
}

export function ensureScrapedHeroesDir(apiDir, repoRoot) {
  const rel = path.relative(repoRoot, apiDir);
  if (!fs.existsSync(apiDir)) {
    throw new Error(
      `Missing gitignored scrape directory '${rel}'. Populate ${rel}/<hero>.json from your local scrape archive before running this script.`,
    );
  }
  const files = fs.readdirSync(apiDir).filter((f) => f.endsWith('.json'));
  if (files.length === 0) {
    throw new Error(
      `Directory '${rel}' contains 0 hero JSON files (scraped-data/ is gitignored). Extract or run the local scraper into '${rel}' first.`,
    );
  }
}

export function parseHeroCards(heroSlug, apiDir, repoRoot) {
  const filePath = path.join(apiDir, `${heroSlug}.json`);
  if (!fs.existsSync(filePath)) {
    throw new Error(
      `Missing hero scrape file: ${path.relative(repoRoot, filePath)} (scraped-data/ is gitignored — restore local scrape archive first).`,
    );
  }

  const parsed = JSON.parse(fs.readFileSync(filePath, 'utf8'));
  const data = parsed?.nodes?.[2]?.data;
  if (!Array.isArray(data)) {
    throw new Error(`Unexpected scrape format: ${path.relative(repoRoot, filePath)}`);
  }

  const heroSchema = data[1];
  const heroName = resolveValue(data, heroSchema?.name) ?? heroSlug;
  const bySlug = new Map();

  for (const item of data) {
    if (!item || typeof item !== 'object') continue;
    if (item.hero !== 1 && item.hero !== 2) continue;

    const cardSchema = resolveValue(data, item.card);
    if (!cardSchema || typeof cardSchema !== 'object') continue;

    const title = resolveValue(data, cardSchema.title);
    if (!title || typeof title !== 'string') continue;

    const cardSlug = slugify(title);
    if (!cardSlug || bySlug.has(cardSlug)) continue;

    bySlug.set(cardSlug, {
      id: cardSlug,
      title,
      image: resolveValue(data, item.image),
      imageRu: parseRuImage(data, item),
    });
  }

  return {
    id: heroSlug,
    name: heroName,
    cards: [...bySlug.values()].sort((a, b) => a.title.localeCompare(b.title)),
  };
}
